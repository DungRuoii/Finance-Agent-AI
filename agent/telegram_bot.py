"""Telegram Bot Handlers"""
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from .config import TELEGRAM_BOT_TOKEN
from .gemini_handler import markdown_to_html

logger = logging.getLogger(__name__)


class TelegramBot:
    """Telegram Bot Handler"""

    def __init__(self, gemini_handler):
        if not TELEGRAM_BOT_TOKEN:
            raise ValueError("❌ TELEGRAM_BOT_TOKEN not found in .env")

        self.gemini_handler = gemini_handler
        self.application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
        self._setup_handlers()

    def _setup_handlers(self):
        """Setup command and message handlers"""
        self.application.add_handler(CommandHandler("start", self.start_command))
        self.application.add_handler(CommandHandler("help", self.help_command))
        self.application.add_handler(CommandHandler("stop", self.stop_command))
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        welcome = """
🤖 <b>Chào mừng đến với VN Stock Bot!</b>

✅ Tra cứu giá cổ phiếu
✅ Phân tích tin tức doanh nghiệp

<b>Cách dùng:</b>
📈 "Giá FPT bao nhiêu?"
📰 "Tình hình Vinamilk thế nào?"

/help - Hướng dẫn
/stop - Reset cuộc trò chuyện
        """
        await update.message.reply_text(welcome, parse_mode='HTML')

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_text = """
<b>📖 Hướng dẫn sử dụng</b>

<b>1️⃣ Tra giá:</b> "Giá FPT?"
<b>2️⃣ Phân tích:</b> "Phân tích FPT 1 tháng"

<b>⏱️ Thời gian:</b> 1 tuần, 1 tháng, 2 tháng, 3 tháng, 6 tháng, 1 năm
<b>📊 Mã phổ biến:</b> FPT, VNM, VCB, VHM, VIC, HPG, MSN
        """
        await update.message.reply_text(help_text, parse_mode='HTML')

    async def stop_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /stop command"""
        user_id = update.effective_user.id
        deleted = self.gemini_handler.delete_session(user_id)
        if deleted:
            await update.message.reply_text("⛔ <b>Đã reset</b>", parse_mode='HTML')
        else:
            await update.message.reply_text("⚠️ Chưa có phiên nào để reset")

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle text messages"""
        user_message = update.message.text
        user_id = update.effective_user.id
        username = update.effective_user.username or update.effective_user.first_name

        logger.info(f"User [{username}]: {user_message}")
        await update.message.chat.send_action(action="typing")

        response = await self.gemini_handler.process_message(user_message, user_id)

        # Convert Markdown to HTML
        response_html = markdown_to_html(response)

        # Send with HTML parse mode (with fallback to plain text)
        try:
            if len(response_html) > 4096:
                chunks = [response_html[i:i + 4096] for i in range(0, len(response_html), 4096)]
                for chunk in chunks:
                    await update.message.reply_text(chunk, parse_mode='HTML')
            else:
                await update.message.reply_text(response_html, parse_mode='HTML')
        except Exception as e:
            logger.warning(f"HTML parse error, sending plain text: {e}")
            if len(response) > 4096:
                chunks = [response[i:i + 4096] for i in range(0, len(response), 4096)]
                for chunk in chunks:
                    await update.message.reply_text(chunk)
            else:
                await update.message.reply_text(response)

        logger.info(f"Bot response sent ({len(response)} chars)")

    async def start_async(self):
        """Start bot asynchronously"""
        logger.info("🤖 Starting Telegram Bot...")

        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling(allowed_updates=Update.ALL_TYPES)

        logger.info("✅ Bot is running. Press Ctrl+C to stop.")

        try:
            import asyncio
            while True:
                await asyncio.sleep(1)
        except:
            pass

    async def stop_async(self):
        """Stop bot gracefully"""
        logger.info("🛑 Stopping bot...")
        await self.application.updater.stop()
        await self.application.stop()
        await self.application.shutdown()
