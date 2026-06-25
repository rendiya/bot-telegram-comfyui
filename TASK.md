# TASK.md — Telegram Bot with LLM + Anima (Stable Diffusion)

## Project Context

An AI-based Telegram Bot integrating two separate pipelines within a **Local Machine** ecosystem:
- **LLM** (via local Ollama) for chatting, Q&A, intent determination, and dynamic prompt expansion.
- **Anima** (via ComfyUI API) for high-quality anime/illustration image generation.

**Target Hardware:** RTX 3060 12GB VRAM + Core i3-12100F + 16GB RAM  
**Current Stack:** Pure Python, `python-telegram-bot` (v21+ Async), SQLite, Ollama, ComfyUI.  
*(Note: The old architecture relying on FastAPI, Redis, and Celery **has been scrapped** to simplify installation, save overhead, and maximize stability in single-machine deployments).*

---

## Target Directory Structure

```text
telegram-bot/
├── main.py                  # Entry point (python-telegram-bot ApplicationBuilder)
├── cli.py                   # Unified CLI Router for utilities
├── config.py                # Environment variables & Token System Limits configuration
├── requirements.txt
├── .env.example
├── README.md
├── ARCHITECTURE.md
├── TASK.md
│
├── bot/
│   ├── __init__.py
│   ├── handlers.py          # Telegram message handlers & VRAM Async Lock
│   ├── router.py            # Basic command router (intent classifier)
│   └── formatter.py         # Format responses for Telegram
│
├── services/
│   ├── __init__.py
│   ├── llm_service.py       # Ollama API communication logic & Token Rules Injection
│   ├── sd_service.py        # HTTP API communication to ComfyUI
│   ├── session_service.py   # SQLite wrapper for Sessions, Quotas, and RAG Memory
│   └── search_service.py    # Zero-dependency Web Scraper (DuckDuckGo Lite)
│
├── utils/
│   ├── check_quota.py       # Check daily tokens leaderboard
│   ├── read_logs.py         # Read LLM context
│   ├── reset_db.py          # Nuclear wipe SQLite DB
│   ├── reset_quota.py       # Reset daily limits
│   ├── dataset_lora.json    # Training dataset for Prompt Engineer
│   ├── generate_dataset.py  # Dataset generator script
│   └── train_lora.py        # Unsloth Fine-Tuning & GGUF export script
│
└── workflows/
    └── anima_preview.json   # ComfyUI workflow template for Anima (API format)
```

---

## TASK 1 — Project Setup & Configuration (Completed)

### 1.1 Create `requirements.txt`
Dependencies simplified:
```text
python-telegram-bot>=21.0
aiohttp>=3.9.0
python-dotenv>=1.0.0
Pillow>=10.0.0
```

### 1.2 Environment Setup `config.py` & `.env`
- Loads Ollama & ComfyUI API URLs.
- Loads Telegram Token.
- Sets behavior configurations such as chat context limit (`MAX_CONTEXT_MESSAGES`), memory duration (`SESSION_TTL_SECONDS`).
- Sets Daily Token Quota pricing (1000 limit/day, Image Cost 250, Translation Cost 50).

---

## TASK 2 — Session & Token Management (Completed)

**File:** `services/session_service.py`
Replaced Redis with **pure SQLite** for efficiency in the local ecosystem. The `chat_sessions.db` file is auto-generated upon first access.

- **History Function:**
  Stores conversation arrays. If `last_updated` exceeds `SESSION_TTL_SECONDS` (e.g., 30 minutes), history is automatically cleared. Caps max history size to the last 10 messages to prevent token explosion when calling the LLM.
- **Quota Function (Transaction Ledger):**
  Each user has their daily token limit strictly monitored. Replaced the old cumulative structure with a **Transaction Ledger**. Every token deduction records the `used_tokens`, `keterangan` (e.g., Chatbot AI, Image Generation), and timestamp. Reset triggers accurately using `WIB_TZ` (UTC+7).
- **RAG Long-Term Memory**:
  A `user_profiles` table persistently stores user facts extracted by the AI, acting as a lightweight long-term memory system across session resets.

---

## TASK 3 — LLM Service (Completed)

**File:** `services/llm_service.py`
Smart Ollama LLM functions using default model `qwen3.5:4b`. Uses a dynamic *system prompt*.

- **Dynamic Token Pricing Injection**: The AI is informed of the user's current remaining quota via function arguments, allowing it to answer specifically (e.g., *"You only have 155 tokens left!"*).
- **Conversational Image Action**: The system no longer uses a rigid `/imagine` bot command. The AI is taught to output the `[IMAGE: <prompt>]` tag if it detects the user wants an image generated.
- **Smart Revision Tool**: The AI is taught to recognize image revision intents. If a user asks to "change the color to red", the AI prints the `[IMAGE: <prompt> | REVISE]` tag.
- **Token Discount Calculation**: To avoid complaints like *"why is my quota gone when I only asked a question"*, the raw LLM token cost is divided (`// 10`), making simple Q&A extremely cheap. Maximum chat token cap is set to 20 to prevent hallucination over-billing.
- **Danbooru Tag Enforcement**: The system strictly instructs the AI to generate comma-separated Danbooru tags for stable diffusion rather than long natural English sentences, improving generation accuracy.

---

## TASK 4 — SD Service (ComfyUI) (Completed)

**File:** `services/sd_service.py`
HTTP polling logic against the local ComfyUI interface (port 8188). 

- **Seed Injection**: If not a revision, the function generates a random `seed` (`random.randint`). It then overrides the KSampler node (Node `19` in `anima_preview.json`).
- **Prompt Injection**: Overrides the positive CLIPTextEncode node (Node `11`) and negative node (Node `12`).
- **Memory Release**: Calls the `/free` endpoint on ComfyUI after rendering an image so VRAM is cleared while the bot is idling or serving Ollama text requests.

---

## TASK 5 — Message Routing & Handling (Completed)

**File:** `bot/router.py`, `bot/handlers.py`

- **Global VRAM Lock**: `gpu_lock = asyncio.Lock()` added before `chat()` and `_process_image()`. Guarantees no more than 1 heavy AI process will fight for the 12GB VRAM simultaneously, even if requested by two different users at the exact same second.
- **Image Revision Memory**: Stored in a python dictionary `user_last_seed`. If the `| REVISE` tag is caught in the LLM reply, the system reuses the same seed from memory, yielding image consistency (face/pose remains the same, clothes/colors can change).
- **Agentic Web Search Loop**: If the LLM generates a `[SEARCH: <query>]` tag, the handler intercepts it, performs a zero-dependency web search via DuckDuckGo Lite, injects the results back into the system context, and recursively asks the LLM to process the result before replying to the user.
- **Free Commands Routing**: Basic commands like `/token`, `/kuota`, `/reset`, `/resetquota` are not passed to the LLM for evaluation, but answered directly by static Python system logic. This does not deduct user quota at all.

---

## TASK 6 — Content Moderation & Fixes (Completed)

- **IPv6 Networking Fix**: Updated `.env` to map URLs to `127.0.0.1` instead of `localhost` to prevent `aiohttp` resolving to IPv6 loopbacks on Windows causing `TargetMachineRefused` errors.
- **NSFW Auto-Sanitizer**: Implemented a structural Regex filter inside `bot/handlers.py` (`sanitize_prompt()`). Instead of returning an error when a user inputs a slightly unsafe term, the bot gracefully scrubs/deletes the bad word from the text and executes the generation safely. 
- **Admin Utilities**: Consolidated all admin scripts (`check_quota`, `reset_db`, `read_logs`, etc.) into a unified `cli.py` router. All utility scripts were migrated to the `utils/` directory to clean up the project root.

---

## TASK 7 — LoRA Fine-Tuning & Interactivity (Completed)

**Files:** `utils/train_lora.py`, `utils/generate_dataset.py`, `bot/router.py`

- **Prompt Engineer Fine-Tuning**: Switched the base model to `Qwen 2.5 3B` and trained a custom LoRA adapter using the **Unsloth** framework on local Windows hardware (Triton bypassed). The resulting weights are merged and automatically exported as a 4-bit `GGUF` file directly ready for Ollama (`bot-prompt-lora`).
- **Interactive Prompts**: Added a feature where users can ask for "just the prompt" without triggering ComfyUI. The Python handler dynamically intercepts `[IMAGE: ...]` tags, strips them, displays the raw tags, and interactively asks the user *"Do you want me to generate this image now?"*.
- **Anti-Catastrophic Forgetting**: Because the intense LoRA training causes the AI to hallucinate about token rules, the `bot/router.py` was upgraded with native Regex to intercept natural language queries about "tokens" or "quotas" and bypass the LLM entirely, ensuring 100% accurate billing answers.