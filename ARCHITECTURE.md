# ARCHITECTURE.md — Technical Architecture
# Telegram AI Bot: LLM Chat + Anima Image Generation

**Version:** 2.0 (Pure Python + SQLite)  
**Hardware Requirements:** RTX 3060 12GB · Core i3/i5 · 16GB RAM

---

## 1. Overview

The application architecture has been revised from the complex original design (FastAPI + Celery + Redis) into a pure `asyncio`-based *monolith* that is much more stable, lightweight, and very easy to manage in a local machine environment.

```text
┌─────────────────────────────────────────────────────────────────┐
│                        TELEGRAM SERVERS                         │
└──────────────────────────┬──────────────────────────────────────┘
                           │ Long-Polling (python-telegram-bot)
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                      BOT APPLICATION                            │
│                                                                 │
│   Update Fetcher → Intent Router → Global GPU Async Lock        │
│                           │                                     │
│              ┌────────────┴────────────┐                        │
│              ▼                         ▼                        │
│     SQLite DB (Sessions)         LLM / SD / Search              │
│    (RAG Profiles, Quotas)      (Ollama, ComfyUI, Web)           │
└────────────────────────────────────────┬────────────────────────┘
                                         │
                   ┌─────────────────────┴─────────────────────┐
                   ▼                                           ▼
         ┌──────────────────┐                       ┌──────────────────────┐
         │  OLLAMA SERVICE  │                       │   COMFYUI SERVICE    │
         │                  │                       │                      │
         │  qwen3.5:4b      │                       │  Anima Preview       │
         │  ~3.5GB VRAM     │                       │  ~5.5GB VRAM         │
         │  port: 11434     │                       │  port: 8188          │
         └──────────────────┘                       └──────────────────────┘
                   │                                           │
                   └─────────────────────┬─────────────────────┘
                                         ▼
                                RTX 3060 12GB VRAM
                           (Protected by Async Lock)
```

---

## 2. Components & Responsibilities

### 2.1 Bot Router & Handlers (`bot/router.py`, `bot/handlers.py`)
- Receives input from Telegram using the *async long-polling* technique.
- Analyzes basic *intent* (Is this a special command or just chat?).
- Provides a *Global Asyncio Lock* (`gpu_lock`) ensuring that calls to the LLM and ComfyUI are executed serially. This is crucial to prevent OOM (Out of VRAM) on a 12GB GPU when two heavy requests arrive simultaneously.
- Parses dynamic tags from the LLM (e.g., detecting `[IMAGE: prompt | REVISE]`) to trigger *Image Generation*.
- **NSFW Auto-Sanitizer**: Intercepts `[IMAGE: ...]` prompts *before* they are sent to ComfyUI. Automatically strips any hardcoded NSFW/sensitive keywords using regex, ensuring that the local ecosystem generates safe images without blatantly rejecting the user's request.
- Stores the last KSampler *seed* per user in memory for *Smart Revision* purposes.
- **Agent Loop**: Parses `[SEARCH: ...]` tags, triggers the Web Search Service, and loops the result back into the LLM context automatically.
- **Catastrophic Forgetting Intercepts**: Since the LLM is heavily fine-tuned via LoRA to prioritize image prompts, the Python router intercepts token/quota queries using native regex before they reach the LLM, ensuring perfect accuracy for billing questions.

### 2.2 LLM Service (`services/llm_service.py`)
- Fully responsible for communicating with the local Ollama API.
- Sends a complex *System Prompt* injected with real-time data such as the **user's remaining quota**.
- Acts as the primary decision-maker: whether the conversation only needs a text reply, or if it should issue an image command (`[IMAGE: ...]`) based on the user's natural language request.
- Mathematically converts raw token billing (dividing the raw token count by 10 to make chatting significantly cheaper according to requirements).

### 2.3 SD Service (`services/sd_service.py`)
- Responsible for the ComfyUI API.
- Reads the workflow template file (`workflows/anima_preview.json`), then *injects* the positive prompt, negative prompt, and *seed*.
- *Polls* the ComfyUI `/history` endpoint to monitor image generation progress until completion.
- Triggers *VRAM Cache* release (ComfyUI `/free` API) every time an image finishes rendering.

### 2.4 Session Service (`services/session_service.py`)
- A pure **SQLite** *Database Abstraction* system. Automatically creates the `chat_sessions.db` file on the first program run.
- **`sessions` Table**: Stores and retrieves the LLM's *context memory* (limited to the last 10 messages) with a *Time To Live* (TTL) system.
- **`user_quotas` Table (Transaction Ledger)**: Operates strictly as an append-only ledger system to track daily **AI Token Credits**. It records the `used_tokens` and a description (`keterangan`) for every AI interaction. Daily limits dynamically reset via a UTC+7 localized timestamp.
- **`user_profiles` Table**: Implements Long-Term RAG Memory by permanently storing user facts extracted by the LLM.

### 2.5 Search Service (`services/search_service.py`)
- A zero-dependency web scraper that fetches HTML from DuckDuckGo Lite.
- Uses standard Python libraries (`urllib`, `re`) to provide the LLM with real-time internet knowledge.

---

## 3. Data Flow: Conversational Image Generation

Instead of using rigid *Slash Commands* (`/imagine`), this bot processes images entirely via the LLM's intelligence:

1. **Input**: User types *"Try making a picture of a mountain landscape"*.
2. **LLM Analysis**: Ollama receives the input and its `System Prompt` instructs it: *"Since this user is asking for an image, you must insert the tag [IMAGE: <english prompt>]"*.
3. **LLM Output**: Ollama replies *"Sure, here is a mountain landscape for you! [IMAGE: masterpiece, best quality, mountain, nature, beautiful scenery]"*.
4. **Tag Parsing**: `handlers.py` catches the `[IMAGE: ...]` tag, strips it from the text message, and sends the clean text to Telegram.
5. **Image Processing**: The English prompt generated by Ollama is extracted and passed to the `_process_image()` function. If the user adds the instruction *"change the sky to night"*, Ollama outputs `[IMAGE: ... | REVISE]`, and `handlers.py` will reuse the exact same *seed* from the previous cycle.
6. **Delivery**: The image is successfully rendered by ComfyUI, and the bot fetches it from the output directory to send to the user.

---

## 4. VRAM Management Policy

This architecture is specifically designed to run stably on systems with tight VRAM constraints (like 12GB):
- **Synchronous Execution**: The `gpu_lock` in `handlers.py` forces a strict *first-in-first-out* queue for all requests requiring VRAM.
- **Model Unloading**: Ollama is configured not to hold too much memory when idle. ComfyUI is instructed to clear its VRAM *cache* (`free_comfyui_memory()`) after every *render*.
- **Budgeting**: ComfyUI Anima (~5.5GB) + Ollama Qwen 2.5 (~2.5GB) = ~8GB Total Load. This leaves ~4GB of breathing room for the OS & *attention scaling*.
