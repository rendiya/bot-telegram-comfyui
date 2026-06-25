"""
Script ini menggunakan framework Unsloth untuk melatih LoRA dengan cepat.
PERHATIAN: Unsloth paling baik dijalankan di Google Colab (Linux) atau WSL di Windows.
Untuk instalasi Unsloth di Windows native, silakan rujuk ke dokumentasi resmi Unsloth:
https://github.com/unslothai/unsloth
"""

import os
# --- MATIKAN TRITON & COMPILER UNTUK WINDOWS ---
os.environ["TORCH_COMPILE_DISABLE"] = "1"
os.environ["UNSLOTH_ENABLE_TRITON"] = "0"

import torch
from unsloth import FastLanguageModel
from datasets import load_dataset
from trl import SFTTrainer
from transformers import TrainingArguments

# 1. Konfigurasi Dasar
max_seq_length = 2048 
dtype = None # Auto detect
load_in_4bit = True # Gunakan 4-bit quantization agar muat di VRAM 12GB (RTX 3060)

# Gunakan base model Llama-3.2-3B-Instruct
MODEL_NAME = "unsloth/Llama-3.2-3B-Instruct"

print("⏳ Memuat model dari HuggingFace...")
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name = MODEL_NAME,
    max_seq_length = max_seq_length,
    dtype = dtype,
    load_in_4bit = load_in_4bit,
)

# 2. Tambahkan LoRA Adapter
print("⏳ Menyuntikkan LoRA adapter...")
model = FastLanguageModel.get_peft_model(
    model,
    r = 16, # Rank: 16 adalah nilai yang cukup baik untuk prompt generation
    target_modules = ["q_proj", "k_proj", "v_proj", "o_proj",
                      "gate_proj", "up_proj", "down_proj",],
    lora_alpha = 16,
    lora_dropout = 0,
    bias = "none",
    use_gradient_checkpointing = True, # Ubah ke True (bukan "unsloth") agar tidak memakai Triton di Windows
    random_state = 3407,
    use_rslora = False,
    loftq_config = None,
)

# 3. Format Dataset (Alpaca / Instruction format)
alpaca_prompt = """Di bawah ini adalah instruksi dari user. Tuliskan respon yang sesuai dengan mengutamakan format tag Stable Diffusion [IMAGE: ...].

### Instruksi:
{}

### Respon:
{}"""

EOS_TOKEN = tokenizer.eos_token

def formatting_prompts_func(examples):
    instructions = examples["instruction"]
    outputs      = examples["output"]
    texts = []
    for instruction, output in zip(instructions, outputs):
        text = alpaca_prompt.format(instruction, output) + EOS_TOKEN
        texts.append(text)
    return { "text" : texts, }

# Load file JSON yang sudah kita buat
dataset_path = os.path.join(os.path.dirname(__file__), "dataset_lora.json")
if not os.path.exists(dataset_path):
    raise FileNotFoundError(f"File dataset tidak ditemukan di: {dataset_path}")

print("⏳ Memuat dataset...")
dataset = load_dataset("json", data_files=dataset_path, split="train")
dataset = dataset.map(formatting_prompts_func, batched = True,)

# 4. Mulai Training
print("🚀 Memulai proses training LoRA...")
trainer = SFTTrainer(
    model = model,
    tokenizer = tokenizer,
    train_dataset = dataset,
    dataset_text_field = "text",
    max_seq_length = max_seq_length,
    dataset_num_proc = 2,
    packing = False,
    args = TrainingArguments(
        per_device_train_batch_size = 2,
        gradient_accumulation_steps = 4,
        warmup_steps = 5,
        max_steps = 60, # TINGKATKAN INI KE 100-300 jika data json-nya sudah banyak!
        learning_rate = 2e-4,
        fp16 = not torch.cuda.is_bf16_supported(),
        bf16 = torch.cuda.is_bf16_supported(),
        logging_steps = 1,
        optim = "adamw_8bit",
        weight_decay = 0.01,
        lr_scheduler_type = "linear",
        seed = 3407,
        output_dir = "outputs",
    ),
)

trainer_stats = trainer.train()

# 5. Export ke GGUF (Format Ollama)
print("💾 Menyimpan model ke format GGUF untuk Ollama...")
import shutil
try:
    # Hapus folder lama agar sisa file adapter sebelumnya (Qwen) tidak ikut ter-load!
    if os.path.exists("model_lora"):
        shutil.rmtree("model_lora")
    if os.path.exists("model_lora_raw"):
        shutil.rmtree("model_lora_raw")
    
    # Export langsung sebagai file GGUF q4_k_m
    model.save_pretrained_gguf("model_lora", tokenizer, quantization_method = "q4_k_m")
    
    print("\n" + "="*50)
    print("✅ TRAINING SELESAI!")
    print("="*50)
    print("File GGUF berhasil disimpan di folder 'model_lora'!")
    print("\nLangkah selanjutnya untuk memasukkan ke Ollama:")
    print("1. Buat file bernama 'Modelfile' di dalam folder utils")
    print("2. Isi file tersebut dengan:")
    print("   FROM llama3.2:3b")
    print("   ADAPTER ./model_lora/unsloth.Q4_K_M.gguf")
    print("3. Buka terminal di folder utils, ketik: ollama create bot-prompt-lora -f Modelfile")
    print("4. Ganti OLLAMA_MODEL di .env bot kamu menjadi: bot-prompt-lora")
except Exception as e:
    print(f"\n❌ Gagal menyimpan GGUF. Error: {e}")
    # Fallback save normal LoRA
    model.save_pretrained("model_lora_raw")
    print("Model LoRA raw berhasil disimpan di 'model_lora_raw'.")
