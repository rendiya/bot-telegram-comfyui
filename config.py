import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN tidak boleh kosong. Silakan isi di file .env")

# Ollama
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:4b")

# ComfyUI
COMFYUI_BASE_URL = os.getenv("COMFYUI_BASE_URL", "http://localhost:8188")
COMFYUI_OUTPUT_DIR = os.getenv("COMFYUI_OUTPUT_DIR", "")

# Behavior Settings
try:
    SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", 1800))
    MAX_CONTEXT_MESSAGES = int(os.getenv("MAX_CONTEXT_MESSAGES", 10))
    IMAGE_GENERATION_TIMEOUT = int(os.getenv("IMAGE_GENERATION_TIMEOUT", 600))
    DAILY_TOKEN_LIMIT = int(os.getenv("DAILY_TOKEN_LIMIT", 1000))
    IMAGE_GENERATION_COST = int(os.getenv("IMAGE_GENERATION_COST", 250))
    PROMPT_TRANSLATION_COST = int(os.getenv("PROMPT_TRANSLATION_COST", 50))
except ValueError:
    SESSION_TTL_SECONDS = 1800
    MAX_CONTEXT_MESSAGES = 10
    IMAGE_GENERATION_TIMEOUT = 600
    DAILY_TOKEN_LIMIT = 1000
    IMAGE_GENERATION_COST = 250
    PROMPT_TRANSLATION_COST = 50
