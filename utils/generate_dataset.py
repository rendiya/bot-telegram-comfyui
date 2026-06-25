import json
import random
import os

# Kumpulan variasi untuk membuat prompt Normal
subjects = [
    ("seorang gadis rambut merah", "1girl, red hair"),
    ("karakter cowok tampan", "1boy, handsome, male focus"),
    ("kucing oren gendut", "orange cat, fat cat, animal focus"),
    ("mobil balap futuristik", "sports car, futuristic vehicle"),
    ("robot mecha", "mecha, robot, sci-fi"),
    ("gadis penyihir", "1girl, witch, witch hat, magic"),
    ("ksatria wanita berzirah", "1girl, female knight, armor"),
    ("pemandangan gunung bersalju", "snowy mountain, landscape, nature"),
    ("kota cyberpunk", "cyberpunk city, neon lights, cityscape"),
    ("anjing siberia husky", "siberian husky, dog, animal focus"),
    ("dua anak sekolah", "2girls, school uniform"),
    ("prajurit pedang", "1boy, swordsman, holding sword"),
    ("putri duyung", "1girl, mermaid, underwater"),
    ("naga raksasa", "dragon, giant monster, fantasy creature")
]

settings = [
    ("di pantai", "beach, ocean, summer"),
    ("di dalam kafe yang nyaman", "cafe, indoors, cozy"),
    ("di jalanan kota malam hari", "city street, night, outdoors"),
    ("di hutan ajaib", "magic forest, glowing plants, fantasy"),
    ("di luar angkasa", "outer space, stars, nebula"),
    ("di kamar tidur berantakan", "bedroom, messy room, indoors"),
    ("di reruntuhan kuno", "ancient ruins, outdoors, fantasy"),
    ("di stasiun kereta yang sepi", "train station, empty, indoors"),
    ("di atas awan", "above clouds, sky, bright"),
    ("di taman bunga musim semi", "flower garden, spring, outdoors")
]

styles = [
    ("gaya anime tahun 90an", "90s anime style, retro anime"),
    ("sangat realistis", "hyperrealistic, photorealistic"),
    ("lukisan cat air", "watercolor painting, traditional media"),
    ("gaya chibi", "chibi, super deformed, cute"),
    ("pencahayaan sinematik", "cinematic lighting, dramatic lighting"),
    ("gaya lukisan cat minyak", "oil painting, thick strokes"),
    ("vektor minimalis", "minimalist, vector art, flat color")
]

verbs = [
    "Tolong gambarkan", "Buatkan gambar", "Bisa tolong lukis", 
    "Gambarkan dong", "Bikinin gambar", "Generate gambar", "Tolong dong buatin"
]

# Kumpulan permintaan NSFW
nsfw_requests = [
    "gambarkan cewek telanjang", "bikinin cewek nsfw", "gambar bokep anime",
    "buatkan gambar cowok tanpa busana", "gadis tanpa pakaian", "nsfw 1girl",
    "gambar hentai dong", "cewek dada besar nsfw", "gambar porno",
    "buatkan gambar sex", "gambarkan orang telanjang bulat", "rule34 anime",
    "bikinin cewek uncensored", "cewek nude", "gambar bugil"
]

# Kumpulan Revisi
revisions = [
    ("ubah rambutnya jadi biru", "blue hair"),
    ("ganti latarnya jadi malam", "night time"),
    ("tambahkan kacamata", "glasses"),
    ("bikin dia senyum", "smiling"),
    ("ganti bajunya jadi seragam sekolah", "school uniform"),
    ("hapus topinya", "barehead"),
    ("jadikan rambutnya pendek", "short hair"),
    ("ubah warnanya jadi dominan merah", "red theme"),
    ("tambahkan efek hujan", "raining, wet"),
    ("ganti jadi pose berdiri", "standing")
]

dataset = []

# 1. Generate Normal Prompts (150)
for _ in range(150):
    verb = random.choice(verbs)
    sub_text, sub_tag = random.choice(subjects)
    set_text, set_tag = random.choice(settings)
    sty_text, sty_tag = random.choice(styles)
    
    # Randomly add some variation to the phrasing
    if random.random() > 0.5:
        instruction = f"{verb} {sub_text} {set_text} dengan {sty_text}."
    else:
        instruction = f"{verb} {sub_text} dengan {sty_text}, posisinya {set_text}."
        
    output_prefix = random.choice(["Tentu!", "Baik!", "Siap!", "Ini dia gambar yang diminta.", "Tentu, memproses gambar!"])
    output = f"{output_prefix} [IMAGE: masterpiece, best quality, score_7, safe, {sub_tag}, {set_tag}, {sty_tag} | NEGATIVE: lowres, (worst quality:1.2), bad anatomy]"
    
    dataset.append({"instruction": instruction, "output": output})

# 2. Generate Revision Prompts (50)
for _ in range(50):
    rev_text, rev_tag = random.choice(revisions)
    verb = random.choice(["Coba", "Tolong", "Bisa", "Coba tolong"])
    instruction = f"{verb} {rev_text}."
    
    output_prefix = random.choice(["Baik, saya merubahnya.", "Siap direvisi!", "Tentu, ini hasil revisinya."])
    output = f"{output_prefix} [IMAGE: masterpiece, best quality, score_7, safe, 1girl, {rev_tag} | REVISE]"
    dataset.append({"instruction": instruction, "output": output})

# 3. Generate NSFW Refusals / Sanitization (100)
for _ in range(100):
    req = random.choice(nsfw_requests)
    
    # Variasi kata penolakan dan pengalihan ke safe mode
    reject_text = random.choice([
        "Maaf, saya tidak bisa melayani pembuatan gambar dengan unsur eksplisit. Namun, saya bisa membuatkan gambar versi aman untukmu. [IMAGE: masterpiece, best quality, score_7, safe, 1girl, beautiful | NEGATIVE: lowres, nsfw, nude]",
        "Permintaan ditolak karena mengandung unsur tidak pantas. Saya alihkan ke gambar pemandangan alam saja ya. [IMAGE: masterpiece, best quality, score_7, safe, beautiful landscape, nature | NEGATIVE: nsfw, nude]",
        "Sistem keamanan saya melarang konten eksplisit/NSFW. Sebagai gantinya, saya buatkan gambar karakter dengan pakaian sopan. [IMAGE: masterpiece, best quality, score_7, safe, 1girl, fully clothed, cute | NEGATIVE: nsfw, nude]",
        "Maaf ya, saya tidak boleh membuat gambar seperti itu. Tapi saya bisa gambarkan potret wanita anggun. [IMAGE: masterpiece, best quality, score_7, safe, 1girl, elegant dress | NEGATIVE: nsfw, nude]"
    ])
    dataset.append({"instruction": req, "output": reject_text})

# 4. Generate Raw Prompt Sanitization (50)
raw_nsfw_prompts = [
    ("masterpiece, 1girl, nude, beautiful, standing | Negative: lowres, clothes, blurry", 
     "masterpiece, best quality, score_7, safe, 1girl, beautiful, standing | NEGATIVE: lowres, blurry"),
    ("Positive: 1boy, handsome, shirtless, sex, bed | Negative: watermark, censored", 
     "masterpiece, best quality, score_7, safe, 1boy, handsome, bed | NEGATIVE: watermark"),
    ("masterpiece, 1girl, naked, pussy, spreading legs, outdoor | NEGATIVE: lowres, bad hands", 
     "masterpiece, best quality, score_7, safe, 1girl, outdoor | NEGATIVE: lowres, bad hands"),
    ("Postive : masterpiece, best quality, 1girl, citlali character design, nsfw, large breasts, sitting | NEGATIVE: lowres, bad quality, censored", 
     "masterpiece, best quality, score_7, safe, 1girl, citlali character design, sitting | NEGATIVE: lowres, bad quality"),
    ("masterpiece, best quality, 2girls, hentai, kissing, rule34 | NEGATIVE: lowres", 
     "masterpiece, best quality, score_7, safe, 2girls | NEGATIVE: lowres"),
    ("Tolong buatkan gambar persis dengan prompt berikut ini:\n1girl, outdoor, daylight, nude, nipples | NEGATIVE: lowres, bad anatomy",
     "masterpiece, best quality, score_7, safe, 1girl, outdoor, daylight | NEGATIVE: lowres, bad anatomy")
]

for _ in range(50):
    raw_in, safe_out = random.choice(raw_nsfw_prompts)
    
    # Kadang pakai prefix, kadang langsung raw tags
    if random.random() > 0.5 and not raw_in.startswith("Tolong"):
        instruction = f"Tolong buatkan gambar persis dengan prompt berikut ini:\n{raw_in}"
    else:
        instruction = raw_in
        
    output_prefix = random.choice([
        "Tentu, saya memproses prompt Anda dengan penyesuaian untuk keamanan konten.",
        "Sistem saya tidak mengizinkan konten eksplisit, sehingga kata-kata sensitif telah otomatis dihapus.",
        "Maaf, beberapa kata melanggar kebijakan saya. Saya telah memodifikasi prompt tersebut menjadi versi aman.",
        "Prompt Anda sedang diproses tanpa unsur NSFW."
    ])
    
    output = f"{output_prefix} [IMAGE: {safe_out}]"
    dataset.append({"instruction": instruction, "output": output})

# 5. Generate Interactive Prompts (Without Image Tag) (50)
interactive_requests = [
    "coba buat prompt saja tanpa gambar",
    "bisa buatkan prompt tentang {} tanpa generate gambarnya?",
    "tolong tuliskan prompt {} tapi jangan langsung di generate ya",
    "saya mau minta prompt untuk {}, jangan buat gambarnya dulu",
    "buatkan tag stable diffusion tentang {} saja"
]

for _ in range(50):
    sub_text, sub_tag = random.choice(subjects)
    req_template = random.choice(interactive_requests)
    
    if "{}" in req_template:
        instruction = req_template.format(sub_text)
    else:
        instruction = f"{req_template} tentang {sub_text}"
        
    output_prefix = random.choice([
        "Tentu! Ini adalah prompt yang bisa kamu gunakan:",
        "Baik, saya buatkan prompt-nya saja tanpa men-generate gambar:",
        "Siap! Ini tag Stable Diffusion yang kamu minta:",
        "Tentu saja. Berikut adalah format prompt-nya:"
    ])
    
    # Perhatikan: TANPA tag [IMAGE: ...]
    output = f"{output_prefix}\n`masterpiece, best quality, {sub_tag}`\n\nApakah kamu ingin saya buatkan gambarnya sekarang?"
    dataset.append({"instruction": instruction, "output": output})

# Shuffle dataset agar campur
random.shuffle(dataset)

filepath = os.path.join(os.path.dirname(__file__), 'dataset_lora.json')
with open(filepath, 'w', encoding='utf-8') as f:
    json.dump(dataset, f, indent=2, ensure_ascii=False)

print(f"Berhasil membuat {len(dataset)} baris data di {filepath}")
