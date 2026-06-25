# Local Telegram AI Bot (Ollama + ComfyUI)

A smart Telegram bot that runs entirely **Locally** on your PC/Server. This bot integrates two powerful AIs:
1. **Ollama** for natural language conversation (Chatting, Q&A).
2. **ComfyUI (Stable Diffusion)** for Image Generation.

## ✨ Key Features
- **Conversational Image Generation**: No need for rigid `/imagine` commands. Just ask the AI in normal chat (e.g., *"Please make a picture of a red-haired anime girl"*), and the AI will automatically translate it into a Stable Diffusion prompt and send the photo!
- **Smart Image Revision**: Want to change the shirt color of the previous image? Just say *"Change the shirt to blue"*. The system will use the same *Seed* to revise the previous image without ruining its original pose and face.
- **Agentic Web Search**: The AI can browse the internet autonomously. If you ask for specific character details (e.g. *"Draw Hoshii Miki"*), the bot will search the web using DuckDuckGo Lite to learn her appearance before drawing.
- **Long-Term Memory (RAG)**: The AI extracts personal facts you mention (e.g. *"I love cats"*) and saves them permanently to SQLite. It will remember your preferences forever, even after the session resets.
- **AI Token System (Ledger Quota)**: Equipped with a Token/Credit billing system like premium services. Each user is given a limit of 1000 tokens per day. The system tracks every single token transaction (`python cli.py check-quota`). Chatting consumes very few tokens, while generating an image costs a flat 250 tokens.
- **NSFW Auto-Sanitizer**: Built-in structural filter that automatically scrubs sensitive/NSFW keywords from generated prompts, ensuring the bot remains safe for work without brutally rejecting user requests.
- **Interactive Prompt Suggestions**: Want just the prompt without wasting tokens? The bot intelligently intercepts requests like "only prompt" or "without generating", provides the raw Stable Diffusion tags, and interactively asks if you want to proceed with rendering it.
- **LoRA Fine-Tuned Prompt Engineer**: The LLM core is specifically fine-tuned using Unsloth on a custom dataset, drastically improving its ability to format accurate Danbooru tags for Stable Diffusion.
- **VRAM Safe (Locking System)**: Built to run on a local PC (e.g., RTX 3060 12GB), this bot has a built-in *Asynchronous Lock* mechanism. Ollama and ComfyUI will never collide in VRAM simultaneously to prevent *Out of Memory* (OOM).
- **No Database Setup**: Pure SQLite. The `chat_sessions.db` file is generated automatically on the first run. No need to set up Redis/MySQL!

## 🚀 System Requirements
- Python 3.10+
- [Ollama](https://ollama.com/) running locally (Recommended model: custom `bot-prompt-lora` via Qwen 2.5 3B).
- [ComfyUI](https://github.com/comfyanonymous/ComfyUI) running with *API Format* enabled.

## 📦 Installation
1. Clone this repository.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your Telegram token:
   ```env
   TELEGRAM_BOT_TOKEN=your_telegram_bot_token
   OLLAMA_BASE_URL=http://127.0.0.1:11434
   OLLAMA_MODEL=bot-prompt-lora
   COMFYUI_BASE_URL=http://127.0.0.1:8188
   COMFYUI_OUTPUT_DIR=C:\path\to\ComfyUI\output
   ```

## ⚙️ How to Run
1. Ensure **Ollama** is running: `ollama serve`
2. Ensure **ComfyUI** is running (Recommended flag for 12GB VRAM: `--lowvram`).
3. Run the bot:
   ```bash
   python main.py
   ```
4. The bot is ready to use on Telegram! Type `/start` or just say hi.

## 📝 Available Commands
- `/start` or `/help` : Show help information.
- `/token`, `/kuota`, or `/saldo` : Check remaining daily quota (Free, does not consume tokens).
- `/reset` : Erase the bot's chat memory for the current session.
- `/resetquota` : Reset daily quota (Cheat/Admin).

## 🛠️ Admin Utilities
The project includes a unified CLI tool for database administration:
- `python cli.py check-quota`: Displays a detailed leaderboard and transaction ledger of token usage today, identifying exactly what users spent their tokens on.
- `python cli.py reset-db`: A nuclear option to safely wipe the entire `chat_sessions.db` database and start fresh. (Bot must be stopped before running).
- `python cli.py reset-quota`: Reset all user token quotas to maximum.
- `python cli.py read-logs`: Read the latest raw LLM responses.
