# agent/agent.py
import os
import sys
import asyncio
import json

os.environ['PYTHONIOENCODING'] = 'utf-8'
os.environ['PYTHONUTF8'] = '1'

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

if not os.getenv('GOOGLE_API_KEY'):
    raise ValueError("❌ GOOGLE_API_KEY not found in .env file!")

# ✅ Import vnstock handler
stock_info_dir = os.path.join(os.path.dirname(__file__), '..', 'mcp_servers', 'stock_info')
sys.path.insert(0, stock_info_dir)

from vnstock_handler import VnStockHandler

# Initialize Gemini client
client = genai.Client(api_key=os.getenv('GOOGLE_API_KEY'))

# Initialize VnStock handler
print("Initializing VnStock Handler...")
vnstock_handler = VnStockHandler(source='VCI')
print("✅ VnStock Handler ready")

# Define tools cho Gemini - CHỈ CÒN 1 TOOL
tools = [
    types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name='get_stock_info',
                description='Get current stock price and information for Vietnamese stocks. Use this tool ONLY when user asks about PRICE or current stock data. Input is the stock ticker symbol (e.g., FPT, VCB, VNM).',
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        'symbol': types.Schema(
                            type=types.Type.STRING,
                            description='Stock ticker symbol (e.g., FPT, VCB, ACB, VNM)'
                        )
                    },
                    required=['symbol']
                )
            )
        ]
    )
]


# Tool execution mapping - ĐƠN GIẢN HƠN
def execute_tool(function_name: str, args: dict) -> dict:
    """Execute tool và trả về kết quả"""
    print(f"   🔧 Calling tool: {function_name}")

    if function_name == 'get_stock_info':
        return vnstock_handler.get_stock_info(args['symbol'])
    else:
        return {"error": f"Unknown tool: {function_name}"}


async def chat(message: str):
    """Chat với Gemini và auto-execute tools"""
    print(f"\n👤 User: {message}")
    print("🤖 Agent đang xử lý...")

    # System instruction với knowledge base
    system_instruction = """
        You are a Vietnamese stock market assistant with extensive knowledge of Vietnamese companies.
        
        RULES FOR FINDING STOCK TICKERS:
        1. When user asks to find ticker by company name:
           - FIRST: Try to answer from your knowledge
           - If you are CONFIDENT you know the ticker → Answer directly. The answer needs to be fully detailed.
           - DO NOT say "I don't know" if you actually know the answer
           - You know most Vietnamese companies and their tickers
        
        2. When user asks about PRICE → Use get_stock_info tool with the ticker.
        
        KNOWN TICKERS (you can answer these confidently):
        - FPT: FPT Corporation
        - VNM: Vinamilk
        - VCB: Vietcombank  
        - TPB: Ngân hàng TMCP Tiên Phong (TPBank)
        - VHM: Vinhomes
        - VIC: Vingroup
        - HPG: Hoa Phat
        - MSN: Masan
        - TCB: Techcombank
        - MWG: Mobile World
        - GAS: PetroVietnam Gas
        - ACB: Asia Commercial Bank
        - BID: BIDV
        - CTG: VietinBank
        - STB: Sacombank
        - MBB: MB Bank (Ngân hàng Quân đội)
        - VPB: VPBank
        
        You likely know many more Vietnamese bank and company tickers - use your knowledge!
        
        Always respond in Vietnamese.
        """

    # Tạo chat session
    chat_session = client.chats.create(
        model='gemini-2.5-flash',
        config=types.GenerateContentConfig(
            tools=tools,
            temperature=0.5,
            system_instruction=system_instruction
        )
    )

    # Gửi message
    response = chat_session.send_message(message)

    # Kiểm tra function calls
    max_iterations = 5
    iteration = 0

    while iteration < max_iterations:
        iteration += 1

        # Lấy function calls từ response
        function_calls = []
        for part in response.candidates[0].content.parts:
            if hasattr(part, 'function_call') and part.function_call:
                function_calls.append(part.function_call)

        if not function_calls:
            # Không có function call → trả về text response
            break

        # Execute tất cả function calls
        function_responses = []
        for fc in function_calls:
            result = execute_tool(fc.name, dict(fc.args))
            function_responses.append(
                types.Part(
                    function_response=types.FunctionResponse(
                        name=fc.name,
                        response=result
                    )
                )
            )

        print(f"   ✅ Tools executed: {len(function_calls)}")

        # Gửi function results về Gemini
        response = chat_session.send_message(function_responses)

    # Lấy final text response
    final_text = response.text
    print(f"\n🤖 Agent: {final_text}\n")
    return final_text


async def main():
    """Test agent"""
    print("=" * 70)
    print("🚀 Vietnamese Stock Market Agent (Direct Implementation)")
    print("=" * 70)
    print(f"✅ Model: gemini-2.5-flash")
    print(f"✅ Tools: {len(tools[0].function_declarations)} function")
    print("=" * 70)

    test_queries = [
        "Mã cổ phiếu của công ty Hòa Phát là gì?",
        "Giá cổ phiếu của FPT hôm nay?"
    ]

    for query in test_queries:
        await chat(query)
        print("-" * 70)
        await asyncio.sleep(1)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⛔ Agent stopped by user")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
