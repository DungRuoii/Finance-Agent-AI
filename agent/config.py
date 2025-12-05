"""Configuration and constants"""
import os
from dotenv import load_dotenv
from google.genai import types

load_dotenv()

# API Keys
GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY')
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')

# MCP Servers
MCP_SERVERS = {
    'stock-info': 'mcp_servers/stock_info/stock_info_server.py',
    'news': 'mcp_servers/news/news_simple_server.py'
}

# Gemini Tools
GEMINI_TOOLS = [
    types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name='get_stock_info',
                description='Get current stock price for Vietnamese stocks.',
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        'symbol': types.Schema(
                            type=types.Type.STRING,
                            description='Stock ticker symbol (e.g., FPT, VCB, VNM, HPG)'
                        )
                    },
                    required=['symbol']
                )
            ),
            types.FunctionDeclaration(
                name='analyze_company_news',
                description='Analyze recent news about a Vietnamese company.',
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        'ticker': types.Schema(
                            type=types.Type.STRING,
                            description='Stock ticker symbol'
                        ),
                        'company_name': types.Schema(
                            type=types.Type.STRING,
                            description='Company name'
                        ),
                        'days': types.Schema(
                            type=types.Type.INTEGER,
                            description='Number of days (default 30)'
                        )
                    },
                    required=['ticker']
                )
            )
        ]
    )
]

SYSTEM_INSTRUCTION = """
You are a Vietnamese stock market assistant for Telegram.

IMPORTANT RULES:
1. Remember context from previous messages!
2. When user says "nó", "của nó", "thế còn" → Refer to the stock ticker mentioned in conversation history
3. When user asks about stock price → Use get_stock_info tool
4. When user asks about company situation/news/analysis → Use analyze_company_news tool
5. Extract time period from user question and convert to days parameter:
   - "1 tuần" / "tuần này" → 7 days
   - "2 tuần" → 14 days  
   - "1 tháng" / "tháng này" / "tháng qua" → 30 days
   - "2 tháng" → 60 days
   - "3 tháng" / "quý này" → 90 days
   - "6 tháng" / "nửa năm" → 180 days
   - "1 năm" / "năm nay" → 365 days
   - No time mentioned → default 30 days

6. Always respond in Vietnamese, friendly and conversational
7. You can use **bold** and *italic* for emphasis

Common tickers: FPT, VNM (Vinamilk), VCB (Vietcombank), VHM (Vinhomes), VIC (Vingroup), HPG (Hoa Phat), MSN (Masan), TCB (Techcombank), MWG (Mobile World), ACB, BID (BIDV), CTG (VietinBank)
"""
