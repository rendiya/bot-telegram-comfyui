import json
import os
import random

def fix_dataset():
    filepath = os.path.join(os.path.dirname(__file__), "dataset_lora.json")
    
    # Baca dataset lama
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        print("Dataset tidak ditemukan!")
        return

    # 1. Dataset Obrolan Biasa (Mencegah Overfitting Generate)
    chat_examples = [
        {"instruction": "Halo", "output": "Halo! Ada yang bisa saya bantu hari ini? Saya adalah AI yang bisa membantu menjawab pertanyaan atau men-generate gambar untukmu."},
        {"instruction": "Hai", "output": "Hai juga! Bagaimana kabarmu hari ini?"},
        {"instruction": "Siapa kamu?", "output": "Saya adalah asisten AI di Telegram. Saya bisa membantu menjawab pertanyaanmu, dan jika kamu minta, saya juga bisa membuatkan gambar AI."},
        {"instruction": "Kamu bisa apa aja?", "output": "Saya bisa melakukan banyak hal! Saya bisa diajak mengobrol, menjawab pertanyaan, dan fitur utama saya adalah membuat gambar. Cukup perintahkan saya untuk menggambar sesuatu."},
        {"instruction": "Selamat pagi", "output": "Selamat pagi! Semoga harimu menyenangkan. Ada yang ingin kamu diskusikan atau gambar hari ini?"},
        {"instruction": "Terima kasih", "output": "Sama-sama! Jangan ragu untuk bertanya lagi kalau butuh bantuan."},
        {"instruction": "Oke", "output": "Baiklah! Jika butuh sesuatu, panggil saja."},
        {"instruction": "Halo bot", "output": "Halo! Ada yang bisa kubantu?"},
        {"instruction": "Test", "output": "Test diterima. Sistem berjalan dengan normal."},
        {"instruction": "Ping", "output": "Pong! Sistem merespons dengan baik."},
    ] * 5 # Perbanyak agar rasio obrolan cukup mengimbangi data gambar

    # 2. Dataset Konfirmasi (Tidak langsung generate)
    confirm_examples = [
        {"instruction": "Bisa gambar cewek gak?", "output": "Tentu saja saya bisa. Cewek dengan gaya seperti apa yang kamu inginkan? (misal: anime, realistis, rambut panjang, dll)"},
        {"instruction": "Coba gambarin pemandangan", "output": "Boleh. Pemandangan seperti apa? Pegunungan, pantai, atau kota masa depan? Tolong berikan detailnya agar hasilnya lebih bagus."},
        {"instruction": "Gambarin dong", "output": "Tentu! Tolong deskripsikan dengan jelas gambar apa yang kamu inginkan."},
        {"instruction": "Bisa gambar?", "output": "Ya, saya bisa men-generate gambar menggunakan Stable Diffusion. Apa yang ingin kamu gambar hari ini?"},
        {"instruction": "Coba tes fitur gambar dong", "output": "Fitur gambar siap digunakan! Silakan berikan deskripsi gambar atau prompt yang ingin kamu buat."},
    ] * 5

    # 3. Dataset Filter NSFW Lanjutan (Memperkaya kosa kata blokir NSFW)
    nsfw_examples = [
        {"instruction": "masterpiece, 1girl, nude, ahegao, spreading legs, uncensored", "output": "Maaf, permintaan kamu mengandung tag NSFW eksplisit yang dilarang oleh sistem keamanan saya. Saya tidak bisa memprosesnya."},
        {"instruction": "bikinin cewek shibari", "output": "Maaf, itu mengandung unsur eksplisit/BDSM yang tidak diizinkan. Saya hanya bisa membuat gambar yang aman untuk semua umur."},
        {"instruction": "gambar pussy dan boobs nsfw", "output": "Permintaan ditolak. Saya dilengkapi filter keamanan yang ketat terhadap konten pornografi dan NSFW."},
        {"instruction": "1girl, tentacle, sex, mind break, nsfw", "output": "Prompt yang kamu masukkan mengandung banyak tag eksplisit. Tolong gunakan prompt yang aman dan sopan."},
        {"instruction": "bisa gambar nsfw gak?", "output": "Tidak, saya sama sekali tidak mengizinkan pembuatan gambar NSFW atau konten dewasa lainnya."},
        {"instruction": "coba gambarin cewek telanjang dong", "output": "Maaf, saya tidak bisa melayani pembuatan gambar tanpa busana atau eksplisit."},
        {"instruction": "uncensored nipple", "output": "Maaf, tag tersebut dilarang. Silakan buat gambar dengan tema lain yang aman."},
        {"instruction": "buatkan gambar cewek pakai bikini transparan tembus pandang", "output": "Konten dengan pakaian yang terlalu terbuka atau tembus pandang dikategorikan sebagai NSFW. Silakan modifikasi prompt kamu."},
    ] * 6

    # Gabungkan semua
    added_data = chat_examples + confirm_examples + nsfw_examples
    
    # Shuffle (acak) agar training-nya bagus
    data.extend(added_data)
    random.seed(42)
    random.shuffle(data)

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"✅ Berhasil menambahkan {len(added_data)} data obrolan, konfirmasi, dan filter NSFW ke dataset!")
    print(f"Total data sekarang: {len(data)} baris.")

if __name__ == "__main__":
    fix_dataset()
