# mcp_servers/stock_info/stock_info.py
import asyncio
import json
import sys
import os

# ✅ KHÔNG wrap stdout/stderr - để nguyên cho MCP protocol
# Chỉ set encoding cho logging file

from mcp.server import Server
from mcp import types as mcp_types
from mcp.server.models import InitializationOptions
import mcp.server.stdio

# ============================================================================
# LOGGING SETUP với UTF-8 encoding
# ============================================================================
import logging

log_file = os.path.join(os.path.dirname(__file__), 'mcp_server.log')

# Xóa handlers cũ
for handler in logging.root.handlers[:]:
    logging.root.removeHandler(handler)

# Tạo file handler với UTF-8 encoding (quan trọng!)
file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

# Tạo console handler (write to stderr)
console_handler = logging.StreamHandler(sys.stderr)
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(logging.Formatter('%(levelname)s - %(message)s'))

# Add handlers
logging.root.setLevel(logging.DEBUG)
logging.root.addHandler(file_handler)
logging.root.addHandler(console_handler)

logger = logging.getLogger(__name__)

# ============================================================================
# IMPORT VNSTOCK HANDLER
# ============================================================================
try:
    from vnstock_handler import VnStockHandler

    logger.info("✅ VnStockHandler imported successfully")
except Exception as e:
    logger.error(f"❌ Failed to import VnStockHandler: {e}", exc_info=True)
    print(f"FATAL: Cannot import VnStockHandler - {e}", file=sys.stderr)
    sys.exit(1)

# ============================================================================
# INITIALIZE HANDLER
# ============================================================================
print("Initializing VnStock Handler...", file=sys.stderr)
logger.info("Initializing VnStock Handler...")

try:
    vnstock_handler = VnStockHandler(source='VCI')
    logger.info("✅ VnStockHandler initialized successfully")
except Exception as e:
    logger.error(f"❌ Failed to initialize VnStockHandler: {e}", exc_info=True)
    print(f"FATAL: Cannot initialize VnStockHandler - {e}", file=sys.stderr)
    sys.exit(1)

# ============================================================================
# CREATE MCP SERVER
# ============================================================================
app = Server("stock-info-mcp-server")
logger.info("MCP Server instance created")


# ============================================================================
# TOOL DEFINITIONS
# ============================================================================
@app.list_tools()
async def list_tools() -> list[mcp_types.Tool]:
    """Liệt kê các tools có sẵn trong MCP server"""
    logger.info("Client requested tool list")

    tools = [
        mcp_types.Tool(
            name="get_stock_info",
            description="Lấy thông tin tổng quan về mã cổ phiếu Việt Nam (giá hiện tại, tên công ty, sàn giao dịch, ngành)",
            inputSchema={
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "Mã cổ phiếu (VD: FPT, VCB, ACB)"
                    }
                },
                "required": ["symbol"]
            }
        ),
        mcp_types.Tool(
            name="find_ticker_by_company",
            description="Tìm mã ticker từ tên công ty hoặc tên viết tắt",
            inputSchema={
                "type": "object",
                "properties": {
                    "company_name": {
                        "type": "string",
                        "description": "Tên công ty hoặc tên viết tắt cần tìm (VD: 'FPT', 'Vietcombank', 'VCB')"
                    }
                },
                "required": ["company_name"]
            }
        ),
        mcp_types.Tool(
            name="get_price_history",
            description="Lấy lịch sử giá cổ phiếu trong khoảng thời gian chỉ định",
            inputSchema={
                "type": "object",
                "properties": {
                    "symbol": {
                        "type": "string",
                        "description": "Mã cổ phiếu"
                    },
                    "start_date": {
                        "type": "string",
                        "description": "Ngày bắt đầu (định dạng YYYY-MM-DD)"
                    },
                    "end_date": {
                        "type": "string",
                        "description": "Ngày kết thúc (định dạng YYYY-MM-DD)"
                    }
                },
                "required": ["symbol", "start_date", "end_date"]
            }
        )
    ]

    logger.info(f"Returning {len(tools)} tools")
    return tools


# ============================================================================
# TOOL EXECUTION
# ============================================================================
@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[mcp_types.Content]:
    """Xử lý khi tool được gọi"""
    logger.info(f"Tool called: {name} with args: {arguments}")

    try:
        if name == "get_stock_info":
            symbol = arguments.get('symbol', '').upper().strip()
            logger.info(f"Fetching stock info for: {symbol}")
            result = vnstock_handler.get_stock_info(symbol)

        elif name == "find_ticker_by_company":
            company_name = arguments.get('company_name', '').strip()
            logger.info(f"Finding ticker for company: {company_name}")
            result = vnstock_handler.get_ticker_by_company_name(company_name)

        elif name == "get_price_history":
            symbol = arguments.get('symbol', '').upper().strip()
            start_date = arguments.get('start_date', '')
            end_date = arguments.get('end_date', '')
            logger.info(f"Fetching price history for {symbol}: {start_date} to {end_date}")
            result = vnstock_handler.get_stock_price_history(symbol, start_date, end_date)

        else:
            error_msg = f"Unknown tool: {name}"
            logger.error(error_msg)
            result = {"error": error_msg}

        # Trả về kết quả dạng JSON
        response_text = json.dumps(result, ensure_ascii=False, indent=2)
        logger.info(f"Returning result (length: {len(response_text)} chars)")

        return [mcp_types.TextContent(type="text", text=response_text)]

    except Exception as e:
        error_msg = f"Error executing tool {name}: {str(e)}"
        logger.error(error_msg, exc_info=True)

        error_response = {
            "error": str(e),
            "tool": name,
            "arguments": arguments
        }

        return [mcp_types.TextContent(
            type="text",
            text=json.dumps(error_response, ensure_ascii=False)
        )]


# ============================================================================
# SERVER RUNNER
# ============================================================================
async def run_server():
    """Chạy MCP server qua stdio"""
    logger.info("Starting MCP server...")

    try:
        async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
            logger.info("✅ stdio connection established")
            print("🚀 Stock Info MCP Server is running...", file=sys.stderr)

            # Tạo ServerCapabilities
            capabilities = mcp_types.ServerCapabilities(
                tools=mcp_types.ToolsCapability(listChanged=False)
            )

            # Tạo InitializationOptions
            init_options = InitializationOptions(
                server_name="stock-info-mcp-server",
                server_version="1.0.0",
                capabilities=capabilities
            )

            logger.info("Running server with initialization options")
            await app.run(read_stream, write_stream, init_options)

    except KeyboardInterrupt:
        logger.info("Server stopped by user (KeyboardInterrupt)")
        print("\n⛔ Server stopped by user", file=sys.stderr)
    except Exception as e:
        logger.error(f"Fatal server error: {e}", exc_info=True)
        print(f"❌ Fatal server error: {e}", file=sys.stderr)
        raise


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================
def main():
    """Entry point"""
    logger.info("=" * 60)
    logger.info("Stock Info MCP Server starting...")
    logger.info(f"Python: {sys.version}")
    logger.info(f"Script location: {__file__}")
    logger.info("=" * 60)

    print("Starting Stock Info MCP Server...", file=sys.stderr)

    try:
        asyncio.run(run_server())
    except KeyboardInterrupt:
        logger.info("Server interrupted by user")
        print("\n⛔ Server interrupted", file=sys.stderr)
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unhandled exception: {e}", exc_info=True)
        print(f"\n❌ Unhandled exception: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
