"""Main entry point for VN Stock Bot"""
import asyncio
import logging
from .config import MCP_SERVERS
from .mcp_client import MCPManager
from .gemini_handler import GeminiHandler
from .telegram_bot import TelegramBot

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


async def main():
    """Main entry point"""
    logger.info("=" * 70)
    logger.info("🚀 VN Stock Bot - TRUE MCP Architecture")
    logger.info("=" * 70)

    # Initialize MCP Manager
    mcp_manager = MCPManager()
    success = await mcp_manager.initialize(MCP_SERVERS)
    if not success:
        logger.error("❌ Failed to initialize MCP clients")
        return

    # Initialize Gemini Handler
    gemini_handler = GeminiHandler(mcp_manager)

    # Initialize Telegram Bot
    bot = None
    try:
        bot = TelegramBot(gemini_handler)
        await bot.start_async()

    except KeyboardInterrupt:
        logger.info("\n⚠️ Received stop signal")
    except Exception as e:
        logger.error(f"❌ Bot error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if bot:
            await bot.stop_async()
        await mcp_manager.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("\n⛔ Bot stopped by user")
    except Exception as e:
        logger.error(f"\n❌ Fatal error: {e}")
        import traceback

        traceback.print_exc()
