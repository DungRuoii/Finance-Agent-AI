import sys

# Fix Windows encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', line_buffering=True)
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8', line_buffering=True)

import json
import logging
from news_server import NewsHandler

# Setup logging to stderr
logging.basicConfig(
    stream=sys.stderr,
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Initialize handler
logger.info("🚀 News Simple Server starting...")
try:
    handler = NewsHandler()
    logger.info("✅ NewsHandler initialized")
except Exception as e:
    logger.error(f"❌ Failed to initialize handler: {e}")
    sys.exit(1)


def handle_request(request):
    """Handle JSON-RPC request"""
    try:
        method = request.get('method')
        params = request.get('params', {})
        request_id = request.get('id')

        logger.info(f"📥 Request: {method}")

        if method == 'tools/call':
            tool_name = params.get('name')
            arguments = params.get('arguments', {})

            if tool_name == 'analyze_company_news':
                ticker = arguments.get('ticker', '').upper()
                company_name = arguments.get('company_name', '')
                days = arguments.get('days', 30)

                logger.info(f"📰 Analyzing news: {ticker} ({company_name}) - {days} days")

                result = handler.analyze_company_news(ticker, company_name, days)

                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": result
                }

                logger.info(f"✅ Success: {ticker}")
                return response
            else:
                logger.error(f"❌ Unknown tool: {tool_name}")
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"}
                }

        elif method == 'ping':
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": "pong"
            }

        else:
            logger.error(f"❌ Unknown method: {method}")
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": f"Unknown method: {method}"}
            }

    except Exception as e:
        logger.error(f"❌ Error handling request: {e}", exc_info=True)
        return {
            "jsonrpc": "2.0",
            "id": request.get('id'),
            "error": {"code": -32603, "message": str(e)}
        }


def main():
    """Main loop"""
    logger.info("=" * 60)
    logger.info("📡 Server ready")
    logger.info("=" * 60)

    # Send ready signal
    sys.stdout.write(json.dumps({"status": "ready"}) + "\n")
    sys.stdout.flush()

    try:
        while True:
            line = sys.stdin.readline()

            if not line:
                logger.info("📴 EOF received, exiting...")
                break

            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line)
                response = handle_request(request)

                sys.stdout.write(json.dumps(response) + "\n")
                sys.stdout.flush()

            except json.JSONDecodeError as e:
                logger.error(f"❌ Invalid JSON: {e}")
                error_response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error"}
                }
                sys.stdout.write(json.dumps(error_response) + "\n")
                sys.stdout.flush()

    except KeyboardInterrupt:
        logger.info("⛔ Server stopped by user")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}", exc_info=True)
    finally:
        logger.info("🛑 Server shutdown")


if __name__ == "__main__":
    main()
