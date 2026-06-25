# PRD.md — Product Requirements Document
# Telegram AI Bot: LLM Chat + Anima Image Generation

**Versi:** 1.0  
**Status:** Draft  
**Hardware target:** RTX 3060 12GB · Core i3-12100F · 16GB RAM

---

## 1. Latar Belakang & Tujuan

Bot Telegram yang memungkinkan user berinteraksi dengan LLM untuk percakapan natural dan
menggunakan model Anima (Stable Diffusion berbasis anime) untuk generasi gambar — semuanya
berjalan **100% lokal** tanpa biaya API cloud.

**Tujuan utama:**
- Menyediakan asisten AI berbasis chat yang kontekstual (ingat riwayat percakapan)
- Menyediakan fitur generate gambar anime/ilustrasi dari deskripsi teks
- Berjalan stabil di hardware mid-range (RTX 3060 12GB) tanpa crash VRAM

---

## 2. Target Pengguna

- Pengguna personal yang ingin AI assistant di Telegram
- Penggemar anime yang ingin generate ilustrasi dari prompt teks
- Developer yang ingin memahami integrasi LLM + SD via bot

---

## 3. Fitur

### 3.1 Fitur Wajib (MVP)

#### F-01: Chat Kontekstual & Memori (RAG)
- User bisa mengirim pesan teks biasa dan mendapat balasan dari LLM
- Bot mengingat riwayat percakapan dalam satu sesi (hingga 10 pesan terakhir, expired 30 menit)
- Bot memiliki **Long-Term Memory (RAG)**: mengekstrak fakta personal user dan menyimpannya secara permanen.
- Bot mendukung pencarian web otomatis (Web Agent) jika user menanyakan informasi yang tidak diketahui.
- Mendukung bahasa Indonesia dan Inggris

#### F-02: Generate Gambar Anime
- User memicu generate gambar dengan perintah `/imagine <deskripsi>`
- Deskripsi singkat user di-expand otomatis oleh LLM menjadi prompt SD yang detail
- Gambar dihasilkan menggunakan model Anima via ComfyUI
- Resolusi default: 1024×1024 px
- Bot mengirimkan gambar hasil beserta caption prompt asli user

#### F-03: Reset Sesi
- User bisa menghapus riwayat percakapan dengan `/reset`
- Setelah reset, LLM tidak mengingat percakapan sebelumnya

#### F-04: Antrian Task (Queue)
- Semua task (chat & image) diproses secara async via Celery
- Bot langsung membalas "sedang memproses..." agar user tidak menunggu tanpa feedback
- Task image generation costs a flat 250 tokens.idak bisa paralel dengan task LLM (constraint VRAM)

#### F-05: Health Check
- Endpoint `/health` mengembalikan status semua service (Ollama, ComfyUI, Redis)
- Jika salah satu service mati, bot kirim pesan error yang ramah ke user

#### F-06: NSFW Auto-Sanitizer & Keamanan Konten
- Bot otomatis mendeteksi kata-kata NSFW / sensitif dari prompt gambar
- Alih-alih menolak mentah-mentah, bot otomatis menghapus kata kasar tersebut (Sanitizer) dan memproses sisa prompt yang aman
- Melindungi akun dan environment lokal dari pembuatan gambar eksploitatif

#### F-07: Sistem Kuota Transaksional (Ledger)
- Kuota harian sebesar 1000 token per user
- Seluruh pengurangan token dicatat dalam tabel transaksi rinci (ledger) yang mencatat *keterangan penggunaan* (e.g. Chat, Image, Search)
- Reset terjadi otomatis pada jam 00:00 WIB (Zona Waktu Lokal)

### 3.2 Fitur Tidak Termasuk (Out of Scope untuk MVP)

- Image-to-image (img2img)
- Multi-user concurrent generation (antrian per-user, bukan global)
- Fine-tuning atau training model
- Integrasi cloud API (OpenAI, Anthropic, dll)
- Web dashboard monitoring
- Autentikasi user / whitelist

---

## 4. Perintah Bot

| Perintah | Fungsi |
|---|---|
| `/start` | Tampilkan pesan selamat datang dan daftar perintah |
| `/help` | Sama dengan `/start` |
| `/imagine <teks>` | Generate gambar dari deskripsi teks |
| `/draw <teks>` | Alias untuk `/imagine` |
| `/gambar <teks>` | Alias untuk `/imagine` (bahasa Indonesia) |
| `/reset` | Hapus riwayat percakapan sesi ini |
| Pesan biasa | Chat dengan LLM |

---

## 5. User Stories

### Chat
```
Sebagai user, saya ingin mengirim pesan bebas dan mendapat balasan AI
yang relevan, agar saya bisa bertanya atau ngobrol tanpa format khusus.

Sebagai user, saya ingin AI mengingat konteks percakapan sebelumnya
dalam satu sesi, agar saya tidak perlu mengulang informasi.

Sebagai user, saya ingin bisa mereset percakapan dengan mudah,
agar saya bisa mulai topik baru tanpa konteks lama mengganggu.
```

### Image Generation
```
Sebagai user, saya ingin mendeskripsikan gambar yang saya inginkan
dalam bahasa natural, agar saya tidak perlu tahu format prompt SD.

Sebagai user, saya ingin mendapat feedback segera setelah mengirim
perintah gambar, agar saya tahu bot sedang memproses.

Sebagai user, saya ingin gambar yang dihasilkan berkualitas anime/ilustrasi
yang baik, sesuai dengan deskripsi yang saya berikan.
```

---

## 6. Kriteria Penerimaan (Acceptance Criteria)

| ID | Kriteria | Prioritas |
|---|---|---|
| AC-01 | Bot merespons pesan chat dalam < 30 detik | Wajib |
| AC-02 | Bot mengirim gambar dalam < 120 detik setelah perintah `/imagine` | Wajib |
| AC-03 | Bot tidak crash jika Ollama atau ComfyUI mati | Wajib |
| AC-04 | Bot tidak crash jika dua user kirim pesan bersamaan | Wajib |
| AC-05 | Gambar yang dihasilkan beresolusi minimal 1024×1024 | Wajib |
| AC-06 | History percakapan tidak bocor antar user berbeda | Wajib |
| AC-07 | Total penggunaan VRAM tidak melebihi 11.5GB | Wajib |
| AC-08 | Bot memberikan pesan informatif jika task gagal | Wajib |

---

## 7. Batasan & Constraint

### Hardware
- VRAM maksimal: 12GB (RTX 3060) — LLM dan SD tidak boleh jalan bersamaan
- RAM sistem: 16GB — batasi proses background
- CPU: i3-12100F — bukan bottleneck signifikan untuk inferensi GPU

### Model
- LLM: `bot-prompt-lora` (Qwen 2.5 3B Fine-Tuned via Unsloth) via Ollama
- Diffusion: `anima-preview2.safetensors` (2B parameter)
- Text encoder: `qwen_3_06b_base.safetensors`
- VAE: `qwen_image_vae.safetensors`
- Model Anima **bukan untuk konten realistis** — hanya anime/ilustrasi

### Lisensi Model
- Anima menggunakan **CircleStone Labs Non-Commercial License**
- Bot ini hanya boleh digunakan untuk keperluan non-komersial

---

## 8. Asumsi

- ComfyUI sudah terinstall dan berjalan di `localhost:8188`
- Ollama sudah terinstall dan model `qwen3:4b` sudah di-pull
- Redis sudah terinstall dan berjalan di `localhost:6379`
- Bot token Telegram sudah dibuat via @BotFather
- Server memiliki koneksi internet untuk menerima webhook Telegram

---

## 9. Risiko

| Risiko | Dampak | Mitigasi |
|---|---|---|
| VRAM habis jika LLM & SD jalan bersamaan | Bot crash | `worker_concurrency=1` di Celery |
| ComfyUI timeout saat generate gambar panjang | User menunggu tanpa feedback | Timeout 120 detik + pesan error |
| Prompt expansion LLM menghasilkan prompt tidak sesuai | Gambar tidak relevan | System prompt yang ketat untuk expand prompt |
| Webhook Telegram tidak terjangkau (server lokal) | Bot tidak menerima pesan | Gunakan ngrok atau deploy ke VPS |