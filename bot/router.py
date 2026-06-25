import re
from enum import Enum

class Intent(Enum):
    CHAT = "chat"
    RESET = "reset"
    COMMAND = "command"
    TOKEN = "token"
    RESET_QUOTA = "reset_quota"

def classify_intent(message_text: str) -> tuple[Intent, str]:
    """
    Classify user message intent and return cleaned text without command prefix.
    """
    text = message_text.strip()
    text_lower = text.lower()
    
    if text.startswith(("/start", "/help")):
        return Intent.COMMAND, text
    elif text.startswith(("/reset", "/clear")):
        if text.startswith("/resetquota"):
            return Intent.RESET_QUOTA, text
        return Intent.RESET, text
    elif text.startswith(("/token", "/kuota", "/saldo")):
        return Intent.TOKEN, text
    else:
        # Cek natural language pertanyaan seputar kuota/token
        # Bersihkan tanda baca (tanda tanya, koma, dll) agar deteksi keyword akurat
        clean_text = re.sub(r'[^\w\s]', '', text_lower)
        token_keywords = ["token", "kuota", "saldo", "topup", "top up", "bayar", "gratis", "limit"]
        
        # Cek apakah keyword ada sebagai kata yang berdiri sendiri
        if any(f" {kw} " in f" {clean_text} " for kw in token_keywords):
            return Intent.TOKEN, text
            
        return Intent.CHAT, text

def detect_resolution(prompt: str) -> tuple[int, int]:
    """
    Detect desired image resolution from user prompt.
    Returns (width, height).
    Defaults to 1024x1024 (square).
    """
    prompt_lower = prompt.lower()
    
    # Landscape keywords
    if any(word in prompt_lower for word in ["landscape", "mendatar", "lebar", "memanjang", "horizontal"]):
        return 1216, 832
        
    # Portrait keywords
    if any(word in prompt_lower for word in ["portrait", "potrait", "berdiri", "vertikal", "tinggi"]):
        return 832, 1216
        
    # Default: Square (persegi)
    return 1024, 1024
