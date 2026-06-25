import logging
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters
from config import TELEGRAM_BOT_TOKEN
from bot.handlers import handle_start, handle_message

# Setup Logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def main():
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "your_bot_token_here":
        logger.error("TELEGRAM_BOT_TOKEN belum diatur! Silakan edit file .env.")
        return

    # Initialize Bot Application
    application = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    # Register Handlers
    application.add_handler(CommandHandler("start", handle_start))
    application.add_handler(CommandHandler("help", handle_start))
    
    # Catch standard messages and forward to main message handler (which contains our intent router)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Also catch other commands (like /imagine, /reset) and forward them to message handler
    application.add_handler(MessageHandler(filters.COMMAND, handle_message))

    # Start polling
    logger.info("Bot is starting polling...")
    application.run_polling()

if __name__ == '__main__':
    main()
