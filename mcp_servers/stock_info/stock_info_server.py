"""
Simple MCP Server for Stock Info - JSON-RPC over stdin/stdout
"""
import sys

if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', line_buffering=True)
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8', line_buffering=True)

import json
import logging
from vnstock_handler import VnStockHandler

# Setup logging to stderr
logging.basicConfig(
    stream=sys.stderr,
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Initialize handler
logger.info("🚀 Stock Info Simple Server starting...")
try:
    handler = VnStockHandler(source='VCI')
    logger.info("✅ VnStockHandler initialized")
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

            if tool_name == 'get_stock_info':
                symbol = arguments.get('symbol', '').upper()
                logger.info(f"📊 Getting stock info for: {symbol}")

                result = handler.get_stock_info(symbol)

                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": result
                }

                logger.info(f"✅ Success: {symbol}")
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
    logger.info("📡 Stock Info Simple Server ready")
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
