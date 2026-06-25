import logging
import asyncio
import os
import re
import random
from telegram import Update
from telegram.ext import ContextTypes

from telegram.constants import ParseMode
from bot.router import classify_intent, Intent, detect_resolution
from bot.formatter import format_error_message, format_image_caption, format_chat_response
from services.llm_service import chat, expand_prompt_for_image, unload_ollama
from services.sd_service import generate_image, DEFAULT_NEGATIVE
from services.session_service import clear_history, append_message, get_remaining_quota, deduct_quota, reset_all_quotas, append_user_profile
from services.search_service import search_web
from config import IMAGE_GENERATION_COST, PROMPT_TRANSLATION_COST

logger = logging.getLogger(__name__)

# Global Lock to ensure LLM and SD do not run simultaneously (VRAM constraint)
gpu_lock = asyncio.Lock()

# Global dict to store the last seed used by each user for image generation
user_last_seed = {}

def sanitize_prompt(positive_prompt: str, negative_prompt: str) -> tuple[str, str, bool]:
    nsfw_keywords = [
        r"\bnsfw\b", r"\bnude\b", r"\bnaked\b", r"\bsex\b", r"\bporn\b", r"\bnipple\b", r"\bnipples\b", r"\bniple\b", r"\bpussy\b", 
        r"\bdick\b", r"\bcock\b", r"\bvagina\b", r"\bpenis\b", r"\bcum\b", r"\bhentai\b", r"\brule34\b", r"\br34\b", 
        r"\buncensored\b", r"\bareola\b", r"\bboob\b", r"\bboobs\b", r"\btit\b", r"\btits\b", r"\bpanties\b",
        r"\bunderwear\b", r"\bbra\b", r"\blewd\b", r"\berotic\b", r"\bmasturbation\b", r"\btentacle\b", r"\bcameltoe\b",
        r"\btelanjang\b", r"\bbugil\b", r"\bbokep\b", r"\bporno\b", r"\bmesum\b", r"\bngentot\b", r"\btetek\b", r"\bpayudara\b",
        r"\bkontol\b", r"\bmemek\b", r"\bdesah\b", r"\bcoli\b", r"\bcolmek\b"
    ]
    negative_nsfw_keywords = [
        r"\bcensored\b", r"\bclothes\b", r"\bclothing\b", r"\bdress\b", r"\bpants\b", r"\bskirt\b", r"\bshirt\b"
    ]
    
    is_modified = False
    clean_positive = positive_prompt
    clean_negative = negative_prompt

    for kw in nsfw_keywords:
        if re.search(kw, clean_positive, flags=re.IGNORECASE):
            clean_positive = re.sub(kw, "", clean_positive, flags=re.IGNORECASE)
            is_modified = True
            
    for kw in negative_nsfw_keywords:
        if re.search(kw, clean_negative, flags=re.IGNORECASE):
            clean_negative = re.sub(kw, "", clean_negative, flags=re.IGNORECASE)
            is_modified = True
            
    # Bersihkan koma ganda dan spasi berlebih
    clean_positive = re.sub(r',\s*,', ',', clean_positive).strip(' ,')
    clean_negative = re.sub(r',\s*,', ',', clean_negative).strip(' ,')
    
    return clean_positive, clean_negative, is_modified

async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = (
        "Halo! Saya bot AI yang bisa:\n\n"
        "💬 *Chat* - Kirim pesan biasa untuk ngobrol\n"
        "🎨 *Generate gambar* - Cukup suruh saya lewat chat untuk buatkan gambar!\n\n"
        "Perintah lain:\n/token - Cek sisa kuota harian\n/reset - Hapus riwayat percakapan\n/help - Tampilkan pesan ini"
    )
    await update.message.reply_text(welcome_text, parse_mode=ParseMode.MARKDOWN)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    user_id = update.effective_user.id
    text = update.message.text

    intent, cleaned_text = classify_intent(text)

    if intent == Intent.COMMAND:
        await handle_start(update, context)
    elif intent == Intent.RESET:
        await clear_history(user_id)
        await update.message.reply_text("Riwayat percakapan telah dihapus. 🧹")
    elif intent == Intent.RESET_QUOTA:
        await reset_all_quotas()
        await update.message.reply_text("✅ Seluruh kuota token user telah di-reset kembali penuh!")
    elif intent == Intent.TOKEN:
        remaining = await get_remaining_quota(user_id)
        reply_text = (
            f"💳 **Informasi Token & Kuota AI**\n\n"
            f"Sistem ini memiliki batasan kuota harian untuk menjaga kestabilan peladen:\n"
            f"• **Batas Harian:** 1000 Token (Di-reset penuh setiap hari secara otomatis)\n"
            f"• **Biaya Chat:** ~5 s.d 20 Token per pesan\n"
            f"• **Biaya Gambar:** 250 Token per gambar\n\n"
            f"💰 **Sisa Tokenmu Saat Ini:** {remaining} Token\n\n"
            f"*(Sistem ini 100% GRATIS dan tidak mensyaratkan top-up / uang nyata. Jika kuotamu habis, silakan tunggu sampai besok untuk di-reset!)*"
        )
        await update.message.reply_text(reply_text, parse_mode=ParseMode.MARKDOWN)
    elif intent == Intent.CHAT:
        await _process_chat(update, user_id, text)

async def _process_chat(update: Update, user_id: int, message: str):
    remaining = await get_remaining_quota(user_id)
    if remaining <= 0:
        await update.message.reply_text("Maaf, kuota 1000 AI Token harianmu sudah habis. Silakan coba lagi besok!")
        return

    # --- PRE-FLIGHT NSFW CHECK ---
    # Cegat kata kotor sejak awal agar user mendapat penolakan halus sebelum diproses
    clean_message, _, has_nsfw = sanitize_prompt(message, "")
    if has_nsfw:
        await update.message.reply_text("*(Sistem Keamanan: Maaf, permintaanmu mengandung unsur tidak pantas. Kata-kata nakal telah diblokir otomatis, dan saya akan buatkan versi aman/SFW-nya saja ya!)*", parse_mode=ParseMode.MARKDOWN)
        message = clean_message

    # --- INTERCEPT RAW PROMPT ---
    # Jika user hanya mem-paste tag gambar dari Civitai tanpa instruksi, LLM akan bingung dan blank.
    # Kita deteksi dan paksa tambahkan instruksi.
    msg_lower = message.lower()
    is_raw_prompt = False
    
    sd_keywords = ["masterpiece", "best quality", "1girl", "1boy", "positive:", "negative:", "score_7", "postive"]
    if any(kw in msg_lower for kw in sd_keywords) and "," in message:
        verb_keywords = ["tolong", "buatkan", "gambarkan", "draw", "generate", "bikinin", "lukis", "ubah", "ganti"]
        if not any(vk in msg_lower for vk in verb_keywords):
            is_raw_prompt = True
            
    llm_input = message
    if is_raw_prompt:
        llm_input = f"Tolong buatkan gambar persis dengan prompt berikut ini:\n{message}"
        logger.info(f"Mendeteksi raw prompt dari user {user_id}. Menambahkan instruksi otomatis.")

    await update.message.chat.send_action(action="typing")
    try:
        # Acquire GPU lock before using VRAM
        async with gpu_lock:
            reply, used_tokens = await chat(user_id, llm_input, remaining_quota=remaining)
            await deduct_quota(user_id, used_tokens, keterangan="Chatbot AI")
            
            # --- WEB SEARCH AGENT LOOP ---
            search_match = re.search(r'\[SEARCH:\s*(.*?)\]', reply)
            if search_match:
                search_query = search_match.group(1)
                
                # Kasih tau user bot sedang mencari
                await update.message.chat.send_action(action="typing")
                status_msg = await update.message.reply_text(f"🔍 Mencari di internet: *{search_query}*...", parse_mode=ParseMode.MARKDOWN)
                
                search_result = await search_web(search_query)
                
                # Hapus pesan status
                await status_msg.delete()
                
                # Injeksi hasil pencarian ke memori sebagai balasan user (sistem)
                system_inject = f"Sistem Pencarian Web: Berikut adalah hasil dari pencarian internet untuk kata kunci '{search_query}':\n\n{search_result}\n\nTolong gunakan informasi di atas untuk melengkapi atau memperbaiki jawabanmu kepada saya."
                
                # Panggil LLM lagi secara otomatis!
                reply, additional_tokens = await chat(user_id, system_inject, remaining_quota=remaining)
                await deduct_quota(user_id, additional_tokens, keterangan="Web Search Agent")
            
        # Parse for RAG [FACT: ...] tags
        facts = re.findall(r'\[FACT:\s*(.*?)\]', reply)
        for fact in facts:
            await append_user_profile(user_id, fact)
        
        # Clean the reply from all internal tags before checking for images
        reply = re.sub(r'\[FACT:\s*.*?\]', '', reply)
        reply = re.sub(r'\[SEARCH:\s*.*?\]', '', reply).strip()

        # Cek apakah user HANYA minta teks prompt tanpa digenerate gambarnya
        skip_image = False
        skip_keywords = ["tanpa gambar", "jangan generate", "cuma prompt", "hanya prompt", "teks saja", "tanpa generate", "promptnya saja", "prompt nya aja"]
        if any(kw in msg_lower for kw in skip_keywords):
            skip_image = True

        # Parse for [IMAGE: ...] tag
        match = re.search(r'\[IMAGE:\s*(.*?)\]', reply)
        if match:
            raw_image_prompt = match.group(1)
            is_revise = "| REVISE" in raw_image_prompt.upper()
            
            # Hapus flag REVISE agar prompt bersih, tapi biarkan flag NEGATIVE tetap ada
            image_prompt = re.sub(r'\|\s*REVISE', '', raw_image_prompt, flags=re.IGNORECASE).strip()
            
            # CEK DAN BERSIHKAN NSFW SECARA OTOMATIS
            temp_positive = image_prompt
            temp_negative = ""
            if "| NEGATIVE:" in image_prompt.upper():
                parts = re.split(r'\|\s*NEGATIVE:', image_prompt, flags=re.IGNORECASE)
                temp_positive = parts[0].strip()
                temp_negative = parts[1].strip()
                
            clean_positive, clean_negative, is_modified = sanitize_prompt(temp_positive, temp_negative)
            
            if is_modified:
                logger.warning(f"Auto-sanitized prompt at Chat stage for user {user_id}")
                if clean_negative:
                    image_prompt = f"{clean_positive} | NEGATIVE: {clean_negative}"
                else:
                    image_prompt = clean_positive
            
            if skip_image:
                # Ganti tag [IMAGE: ...] jadi teks prompt biasa agar terlihat natural
                clean_reply = re.sub(r'\[IMAGE:\s*(.*?)\]', r'`\1`', reply).strip()
                clean_reply += "\n\n💡 *Apakah kamu ingin saya buatkan gambarnya sekarang? Cukup balas 'iya buatkan gambar itu'.*"
            else:
                clean_reply = re.sub(r'\[IMAGE:\s*.*?\]', '', reply).strip()
                
            if is_modified:
                clean_reply += "\n\n*(Sistem: Beberapa kata sensitif telah otomatis dihapus dari prompt demi keamanan.)*"
            
            if clean_reply:
                formatted_reply = format_chat_response(clean_reply)
                try:
                    await update.message.reply_text(formatted_reply, parse_mode=ParseMode.MARKDOWN)
                except Exception as e:
                    logger.warning(f"Markdown parse failed, falling back to raw text: {e}")
                    await update.message.reply_text(clean_reply)
                
            if skip_image:
                # INJEKSI KE MEMORI: Beri tahu LLM bahwa dia baru saja menanyakan hal ini!
                await append_message(user_id, "assistant", f"Ini promptnya: {image_prompt}. Apakah kamu ingin saya buatkan gambarnya sekarang?")
            else:
                # Jalankan image processor langsung menggunakan prompt dari LLM
                await _process_image(update, user_id, message, already_expanded_prompt=image_prompt, is_revise=is_revise)
        else:
            if not reply.strip():
                reply = "Maaf, saya sedang memproses terlalu banyak hal. Bisa diulangi?"
            
            formatted_reply = format_chat_response(reply)
            try:
                await update.message.reply_text(formatted_reply, parse_mode=ParseMode.MARKDOWN)
            except Exception as e:
                logger.warning(f"Markdown parse failed, falling back to raw text: {e}")
                await update.message.reply_text(reply)
            
    except Exception as e:
        logger.error(f"Chat error: {e}")
        await update.message.reply_text(format_error_message("llm_unavailable"))

async def _process_image(update: Update, user_id: int, prompt: str, already_expanded_prompt: str = None, is_revise: bool = False):
    remaining = await get_remaining_quota(user_id)
    
    # Hitung estimasi biaya
    estimated_cost = IMAGE_GENERATION_COST
    if not already_expanded_prompt:
        estimated_cost += PROMPT_TRANSLATION_COST
        
    if remaining < estimated_cost:
        await update.message.reply_text(f"Maaf, kuota AI Token tidak cukup untuk membuat gambar. Butuh {estimated_cost} token, sisa tokenmu: {remaining}.")
        return

    status_msg = await update.message.reply_text("⏳ Sedang memproses prompt gambar...")
    try:
        # Acquire GPU lock before using VRAM
        async with gpu_lock:
            # 1. Expand Prompt using LLM (if not already expanded by Chat LLM)
            if already_expanded_prompt:
                expanded_prompt = already_expanded_prompt
            else:
                expanded_prompt = await expand_prompt_for_image(user_id, prompt)
                
            # Parsing Negative Prompt dari LLM
            final_positive = expanded_prompt
            final_negative = DEFAULT_NEGATIVE
            
            if "| NEGATIVE:" in expanded_prompt.upper():
                parts = re.split(r'\|\s*NEGATIVE:', expanded_prompt, flags=re.IGNORECASE)
                final_positive = parts[0].strip()
                custom_negative = parts[1].strip()
                # Gabungkan dengan default negative agar anatomi tetap aman
                final_negative = f"{custom_negative}, {DEFAULT_NEGATIVE}"
            
            # --- NSFW AUTO-SANITIZER ---
            final_positive, final_negative, is_modified_img = sanitize_prompt(final_positive, final_negative)
            if is_modified_img:
                logger.warning(f"Auto-sanitized prompt at Image stage for user {user_id}")
            # ---------------------------

            # Potong kuota gambar + translasi prompt
            await deduct_quota(user_id, estimated_cost, keterangan="Generate Image (ComfyUI)")
            
            # Tentukan seed
            if is_revise and user_id in user_last_seed:
                seed_to_use = user_last_seed[user_id]
                await status_msg.edit_text(f"🎨 Sedang MEREVISI gambar... (Seed: {seed_to_use})")
            else:
                seed_to_use = random.randint(1, 999999999999999)
                user_last_seed[user_id] = seed_to_use
                await status_msg.edit_text("🎨 Sedang generate gambar BARU... (Menunggu VRAM siap)")
            
            # Beri jeda sebentar
            await asyncio.sleep(2)
            
            # Print ke terminal untuk dilihat oleh developer
            logger.info("="*50)
            logger.info(f"PROMPT ASLI DARI USER : {prompt}")
            logger.info(f"POSITIVE PROMPT       : {final_positive}")
            logger.info(f"NEGATIVE PROMPT       : {final_negative}")
            logger.info(f"SEED YANG DIGUNAKAN   : {seed_to_use}")
            logger.info("="*50)
            
            # 2. Generate Image using ComfyUI
            width, height = detect_resolution(prompt)
            image_path = await generate_image(
                positive_prompt=final_positive,
                negative_prompt=final_negative,
                width=width, 
                height=height, 
                seed=seed_to_use
            )
            
        # 3. Send image to telegram
        caption = format_image_caption(prompt)
        if os.path.exists(image_path):
            with open(image_path, "rb") as photo:
                await update.message.reply_photo(photo=photo, caption=caption)
            await status_msg.delete()
            
            # Simpan riwayat pembuatan gambar ke memori AI
            await append_message(user_id, "user", f"Tolong buatkan gambar: {prompt}")
            await append_message(user_id, "assistant", f"[Sistem: Gambar berhasil dibuat dan dikirim ke user dengan prompt visual: {expanded_prompt}]")
        else:
            raise FileNotFoundError(f"Image saved but not found locally at {image_path}")
            
    except Exception as e:
        logger.error(f"Image generation error: {e}")
        await status_msg.edit_text(format_error_message("sd_unavailable"))
