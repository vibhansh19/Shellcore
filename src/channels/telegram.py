"""
ShellCore Telegram Channel Adapter
Low CPU cost adapter for Telegram Bot API.
"""

import logging
from typing import Optional

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from channels.base import ChannelAdapter, ChannelType, Message


class TelegramChannel(ChannelAdapter):
    """Telegram channel adapter using python-telegram-bot."""
    
    def __init__(self, config, event_bus):
        super().__init__(config, event_bus)
        self.logger = logging.getLogger("shellcore.channels.telegram")
        self._app: Optional[Application] = None
        self._bot_token = config.bot_token
    
    @property
    def channel_type(self) -> ChannelType:
        return ChannelType.TELEGRAM
    
    async def initialize(self):
        """Initialize Telegram bot."""
        if not self._bot_token:
            raise ValueError("Telegram bot token not configured")
        
        self.logger.info("[Telegram] Initializing bot...")
        
        # Build application
        self._app = Application.builder().token(self._bot_token).build()
        
        # Add handlers
        self._app.add_handler(CommandHandler("start", self._cmd_start))
        self._app.add_handler(CommandHandler("help", self._cmd_help))
        self._app.add_handler(CommandHandler("status", self._cmd_status))
        self._app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._on_text_message))
        
        # Initialize
        await self._app.initialize()
        
        # Start polling or webhook
        if self.config.webhook_url:
            await self._app.start_webhook(
                listen="0.0.0.0",
                port=self.config.webhook_url.port or 8443,
                webhook_url=str(self.config.webhook_url),
            )
            self.logger.info(f"[Telegram] Webhook started at {self.config.webhook_url}")
        else:
            await self._app.start_polling()
            self.logger.info("[Telegram] Polling started")
        
        self._initialized = True
        self._running = True
    
    async def shutdown(self):
        """Shutdown Telegram bot."""
        if self._app:
            self.logger.info("[Telegram] Shutting down...")
            await self._app.stop()
            await self._app.shutdown()
            self._running = False
            self._initialized = False
    
    async def send_message(self, user_id: str, content: str, reply_to: Optional[str] = None) -> bool:
        """Send message to Telegram user."""
        try:
            await self._app.bot.send_message(
                chat_id=user_id,
                text=content,
                reply_to_message_id=int(reply_to) if reply_to else None,
                parse_mode="Markdown",
            )
            return True
        except Exception as e:
            self.logger.error(f"[Telegram] Send error: {e}")
            return False
    
    async def receive_message(self, raw_data: dict) -> Optional[Message]:
        """Convert Telegram update to standardized message."""
        # Handled by handlers below
        pass
    
    # Command handlers
    async def _cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command."""
        await update.message.reply_text(
            "🤖 *ShellCore* - Your AI Assistant\n\n"
            "I'm running on any hardware, from Raspberry Pi to servers.\n\n"
            "Just send me a message and I'll help you out!",
            parse_mode="Markdown",
        )
    
    async def _cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command."""
        await update.message.reply_text(
            "*Available Commands:*\n\n"
            "/start - Start the bot\n"
            "/help - Show this help\n"
            "/status - Check system status\n\n"
            "Just type any message to chat with me!",
            parse_mode="Markdown",
        )
    
    async def _cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command."""
        import psutil
        
        mem = psutil.virtual_memory()
        status_text = (
            "*System Status* 📊\n\n"
            f"RAM: {mem.percent}% used\n"
            f"Available: {mem.available / 1024 / 1024:.0f} MB\n"
            f"CPU: {psutil.cpu_percent()}%\n\n"
            "✅ All systems operational"
        )
        await update.message.reply_text(status_text, parse_mode="Markdown")
    
    async def _on_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle incoming text messages."""
        if not update.message or not update.message.text:
            return
        
        message = Message(
            id=str(update.message.message_id),
            content=update.message.text,
            channel=ChannelType.TELEGRAM,
            user_id=str(update.effective_chat.id),
            metadata={
                "username": update.effective_user.username if update.effective_user else None,
                "first_name": update.effective_user.first_name if update.effective_user else None,
            },
        )
        
        await self.publish_message(message)
