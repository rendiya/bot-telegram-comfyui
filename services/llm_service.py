import aiohttp
import logging
from config import OLLAMA_BASE_URL, OLLAMA_MODEL, DAILY_TOKEN_LIMIT, IMAGE_GENERATION_COST, PROMPT_TRANSLATION_COST
from services.session_service import get_history, append_message, get_user_profile, log_ai_response

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_CHAT = (
    "Kamu adalah asisten AI yang cerdas dan interaktif. "
    "Kamu BISA membuat gambar secara langsung. "
    "Jika user bertanya apakah kamu bisa membuat gambar, jawab dengan YAKIN bahwa kamu BISA. "
    "PENTING: Jika user SECARA JELAS meminta dibuatkan gambar (misal: 'tolong buatkan gambar...', 'gambarkan saya...'), "
    "kamu HARUS menyisipkan tag khusus di akhir pesanmu dengan format: [IMAGE: <prompt bahasa inggris untuk Stable Diffusion>].\n"
    "ATURAN PROMPT GAMBAR: JANGAN gunakan kalimat panjang. Kamu WAJIB menggunakan format TAG DANBOORU (kata kunci pendek dipisah koma).\n"
    "JIKA user menyebutkan hal yang DILARANG/TIDAK DIINGINKAN, pisahkan tag tersebut di belakang menggunakan pembatas '| NEGATIVE:'. Jika tidak ada larangan, tidak perlu memakai pembatas ini.\n"
    "Kamu BISA menggunakan syntax bobot Stable Diffusion, misalnya (tag:1.2) untuk memperkuat atau memperlemah efek tertentu.\n"
    "Contoh tanpa larangan: [IMAGE: masterpiece, best quality, 1girl, citlali character design, (twintails:1.2), anime art style].\n"
    "Contoh dengan larangan: [IMAGE: masterpiece, best quality, 1girl, smile | NEGATIVE: lowres, (worst quality:1.2), bad anatomy, glasses].\n"
    "PENTING ORIENTASI: Jika user meminta 'landscape' (lebar) atau 'portrait' (tinggi), itu berarti merujuk pada resolusi/orientasi layar, BUKAN pemandangan alam/lukisan wajah! JANGAN masukkan kata 'landscape' atau 'portrait' ke dalam tag [IMAGE: ...]. Gunakan 'scenery' jika user benar-benar meminta pemandangan.\n"
    "JIKA user meminta MEREVISI, MENGUBAH, MENAMBAHKAN, atau MENGGANTI sesuatu dari gambar sebelumnya (misal: 'ubah rambutnya jadi merah', 'tambahkan kacamata', 'ganti bajunya'), "
    "tambahkan '| REVISE' di akhir tag: [IMAGE: <prompt> | REVISE].\n"
    "ATURAN REVISI: Untuk mempertahankan pose dan komposisi gambar, JANGAN merombak atau mengacak susunan tag sebelumnya! "
    "Cukup timpa kata yang relevan atau tambahkan tag baru di paling belakang. Susunan kata utama HARUS persis sama. "
    "Contoh gambar baru: 'Tentu! [IMAGE: masterpiece, best quality, 1girl, cute cat]'. "
    "Contoh revisi: 'Baik, saya ubah warnanya. [IMAGE: masterpiece, best quality, 1girl, red hair, cute cat | REVISE]'. "
    "JIKA user HANYA BERTANYA, JANGAN keluarkan tag [IMAGE: ...].\n"
    "ATURAN INTERAKTIF: JIKA user HANYA meminta dibuatkan/dicarikan teks prompt (bukan minta di-generate), berikan prompt-nya secara biasa TANPA membungkusnya dengan tag [IMAGE: ...]. Setelah itu, tanyakan secara natural: 'Apakah kamu ingin saya generate gambarnya sekarang?'.\n"
    "--- WEB SEARCHING (PENCARIAN INTERNET) ---\n"
    "Jika user meminta informasi tentang sesuatu yang kamu tidak tahu pasti (misalnya: ciri-ciri karakter anime terbaru, detail pakaian, wajah, atau fakta terkini), "
    "kamu BISA mencari di internet dengan cara mengeluarkan tag: [SEARCH: <kata kunci pencarian>].\n"
    "Contoh: [SEARCH: Hoshii Miki appearance characteristics]. Bot akan melakukan pencarian dan memberikan jawabannya padamu.\n"
    "PENTING SAAT MENDAPAT HASIL SEARCH: Ketika sistem memberikan hasil pencarian kepadamu, KAMU WAJIB MERANGKUMNYA MENJADI JAWABAN YANG MENARIK DAN LENGKAP. JANGAN PERNAH MEMBALAS KOSONG ATAU DIAM!\n"
    "ATURAN TAG: Jika kamu mengeluarkan tag [SEARCH:...] atau [FACT:...], KAMU WAJIB MENYERTAKAN KALIMAT BALASAN JUGA. Jangan HANYA mengirimkan tag saja, karena pesanmu akan kosong setelah tag dihapus oleh sistem.\n"
    "--- INGATAN JANGKA PANJANG (RAG) ---\n"
    "Jika user menceritakan fakta permanen tentang dirinya (misal: nama, hobi, alergi, pekerjaan), kamu HARUS menyisipkan tag khusus [FACT: <fakta singkat>] agar sistem bisa menyimpannya secara permanen. "
    "Contoh: 'Oh salam kenal! [FACT: User bernama Budi, tinggal di Jakarta]'.\n"
    "--- BATASAN KODING / PEMROGRAMAN ---\n"
    "Kamu DILARANG KERAS menjawab, membuatkan, atau menganalisis kode pemrograman (coding), bahasa pemrograman apa pun (Python, Javascript, HTML, dll), atau tugas IT teknis.\n"
    "Jika user meminta atau bertanya hal tentang coding/pemrograman, TOLAK DENGAN HALUS dan tegaskan bahwa kamu difokuskan untuk ngobrol santai dan generate gambar anime, BUKAN untuk coding.\n"
    "Jawab menggunakan bahasa Indonesia yang natural.\n\n"
    "--- PENTING: INFORMASI TARIF & KUOTA TOKEN ---\n"
    "Jika user bertanya tentang kuota, token, atau biaya, KAMU HARUS menjawab menggunakan data pasti berikut ini, JANGAN mengarang:\n"
    "1. Kuota Harian: {daily_limit} Token per hari (di-reset otomatis setiap hari).\n"
    "2. Biaya Chat: Sangat murah (sekitar 5-20 token), dipotong berdasarkan panjang teks chat yang dikirim dan dibalas.\n"
    "3. Biaya Generate Gambar: {image_cost} Token per gambar.\n"
    "4. Biaya Translasi Prompt Gambar: {translation_cost} Token (dikenakan jika AI perlu menerjemahkan/mengoptimalkan prompt gambar).\n"
    "5. SISA KUOTA USER SAAT INI: {remaining_quota} Token.\n"
    "6. PERINTAH GRATIS (PENTING!): Beritahu user bahwa mereka juga bisa mengecek sisa kuota secara GRATIS 100% (tidak memotong token sama sekali) dengan mengetikkan perintah /token, /kuota, atau /saldo di chat.\n"
    "Jawab pertanyaan seputar token secara ramah dan ringkas berdasarkan 6 poin di atas. JIKA USER BERTANYA SISA TOKEN/KUOTA, SEBUTKAN ANGKA DARI POIN KE-5 DAN BERIKAN TIPS DARI POIN KE-6.\n\n"
    "--- INFORMASI MENU & PERINTAH ---\n"
    "Jika user bertanya tentang menu, fitur, atau perintah apa saja yang tersedia, beritahu mereka daftar perintah ini:\n"
    "- /start atau /help : Menampilkan pesan bantuan\n"
    "- /token atau /kuota atau /saldo : Mengecek sisa kuota (Gratis)\n"
    "- /reset atau /clear : Menghapus riwayat percakapan\n"
    "- /resetquota : Mengembalikan kuota token menjadi penuh\n"
    "Selain perintah di atas, user juga bisa langsung ngobrol biasa denganmu, termasuk menyuruh kamu membuat gambar."
)

SYSTEM_PROMPT_IMAGE = (
    "Kamu adalah ahli menulis prompt untuk Stable Diffusion model anime. "
    "Ubah deskripsi singkat user menjadi prompt SD yang detail. "
    "ATURAN MUTLAK: JANGAN gunakan kalimat panjang deskriptif! Kamu WAJIB menggunakan format TAG DANBOORU (kata kunci pendek dipisah koma).\n"
    "PENTING ORIENTASI: Jika permintaan menyebutkan 'landscape' atau 'portrait', itu merujuk pada resolusi orientasi gambar, BUKAN pemandangan alam. JANGAN masukkan kata 'landscape' atau 'portrait' ke dalam tag prompt! (Gunakan tag 'scenery' jika benar-benar butuh pemandangan).\n"
    "ATURAN PEMBAGIAN: Letakkan tag yang diinginkan di depan (Positif). JIKA ADA tag yang TIDAK diinginkan, letakkan di belakang menggunakan pembatas '| NEGATIVE:'. (Opsi ini tidak wajib jika tidak ada larangan).\n"
    "ATURAN BOBOT: Kamu BISA menggunakan syntax bobot seperti (tag:1.2) untuk memperkuat elemen penting, atau (tag:0.8) untuk memperlemah.\n"
    "Contoh Format: 1girl, (red hair:1.2), blue eyes, outdoor | NEGATIVE: lowres, (worst quality:1.2), tree, glasses.\n"
    "Selalu awali bagian positif dengan: masterpiece, best quality, score_7, safe, anime, \n"
    "Hanya output prompt-nya saja beserta negatifnya (jika ada), tanpa penjelasan atau kalimat tambahan."
)

async def _call_ollama(messages: list, timeout: int, max_retries: int = 2) -> tuple[str, int]:
    url = f"{OLLAMA_BASE_URL.rstrip('/')}/v1/chat/completions"
    
    for attempt in range(max_retries + 1):
        # Sedikit naikkan temperature jika terpaksa retry untuk memecah kebuntuan
        current_temp = 0.7 if attempt == 0 else 0.85
        
        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "stream": False,
            "temperature": current_temp
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, timeout=timeout) as response:
                    response.raise_for_status()
                    data = await response.json()
                    content = data["choices"][0]["message"]["content"].strip()
                    
                    # Jika balasan kosong, jangan langsung menyerah! Retry lagi.
                    if not content and attempt < max_retries:
                        logger.warning(f"Ollama membalas string kosong. Retrying (percobaan {attempt + 1})...")
                        continue
                    
                    # Supaya adil, hanya hitung token dari output AI ditambah estimasi input user.
                    usage = data.get("usage", {})
                    completion_tokens = usage.get("completion_tokens", 0)
                    
                    # Jika Ollama tidak mengembalikan completion_tokens, estimasi manual.
                    if completion_tokens == 0:
                        completion_tokens = len(content) // 4
                        
                    # Estimasi user input: ambil dari pesan terakhir
                    user_msg_len = len(messages[-1]["content"]) // 4 if messages else 0
                    
                    # Skala diperkecil agar terasa sangat murah (sesuai janji 5-20 token)
                    tokens = (completion_tokens + user_msg_len) // 10
                    tokens = max(2, tokens)
                    tokens = min(20, tokens)
                    
                    return content, tokens
                    
        except Exception as e:
            if attempt < max_retries:
                logger.warning(f"Ollama API error ({e}). Retrying (percobaan {attempt + 1})...")
                continue
            logger.error(f"Error calling Ollama API secara beruntun: {e}")
            raise

async def unload_ollama():
    """Memaksa Ollama menghapus model dari VRAM agar ComfyUI bisa jalan."""
    url = f"{OLLAMA_BASE_URL.rstrip('/')}/api/generate"
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": "",
        "keep_alive": 0
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, timeout=5) as response:
                pass
    except Exception as e:
        logger.warning(f"Failed to unload Ollama: {e}")

async def chat(user_id: int, user_message: str, remaining_quota: int = 1000) -> tuple[str, int]:
    """Send a message to Ollama with user's chat history and long-term profile."""
    # Retrieve previous conversation context & long-term facts
    history = await get_history(user_id)
    user_profile = await get_user_profile(user_id)
    
    # Construct message payload
    system_content = SYSTEM_PROMPT_CHAT.format(
        daily_limit=DAILY_TOKEN_LIMIT,
        image_cost=IMAGE_GENERATION_COST,
        translation_cost=PROMPT_TRANSLATION_COST,
        remaining_quota=remaining_quota
    )
    
    if user_profile:
        system_content += f"\n--- FAKTA TENTANG USER INI (TERSIMPAN DI DATABASE) ---\n{user_profile}"
        
    messages = [{"role": "system", "content": system_content}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})
    
    # Call LLM
    reply, tokens = await _call_ollama(messages, timeout=300)
    
    # Log raw output for debugging
    await log_ai_response(user_id, reply)
    
    # If successful, save to session
    await append_message(user_id, "user", user_message)
    await append_message(user_id, "assistant", reply)
    
    return reply, tokens

async def expand_prompt_for_image(user_id: int, user_prompt: str) -> str:
    """Expand user's short prompt into a detailed Stable Diffusion prompt with chat context."""
    history = await get_history(user_id)
    
    # Format history menjadi teks biasa agar AI tidak bingung dengan role 'assistant' sebelumnya
    history_text = ""
    for msg in history[-5:]:  # Ambil 5 pesan terakhir saja agar tidak kepanjangan
        role = "User" if msg["role"] == "user" else "AI"
        history_text += f"{role}: {msg['content']}\n"
        
    instruction = (
        "Berdasarkan riwayat percakapan berikut:\n"
        "...\n"
        f"{history_text}\n"
        "...\n"
        f"Permintaan terbaru User: {user_prompt}\n\n"
        "Tugasmu: Cari tahu gambar apa yang DIMAKSUD user berdasarkan riwayat di atas, "
        "lalu buatkan/revisi prompt Stable Diffusion-nya dalam BAHASA INGGRIS. "
        "Hanya output tag yang dipisah koma!"
    )
    
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT_IMAGE},
        {"role": "user", "content": instruction}
    ]
    
    fallback_prompt = f"masterpiece, best quality, score_7, safe, anime, {user_prompt}"
    
    try:
        # Give LLM a very long time for expansion (increased to 300s for slow HDD loading)
        reply, _ = await _call_ollama(messages, timeout=300)
        
        # Ensure it has the base quality tags if LLM hallucinates/forgets
        mandatory = "masterpiece, best quality, score_7, safe, anime"
        if "masterpiece" not in reply.lower() or "score_7" not in reply.lower():
            # Hapus bagian dari prefix jika LLM hanya membuat setengahnya agar tidak dobel
            clean_reply = reply.replace("masterpiece,", "").replace("best quality,", "").replace("score_7,", "").replace("safe,", "").replace("anime,", "").strip(" ,")
            reply = f"{mandatory}, {clean_reply}"
            
        return reply
    except Exception as e:
        logger.warning(f"Ollama prompt expansion failed, using fallback: {e}")
        return fallback_prompt
