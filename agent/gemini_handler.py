"""Gemini AI Handler"""
import re
import logging
from google import genai
from google.genai import types
from .config import GOOGLE_API_KEY, GEMINI_TOOLS, SYSTEM_INSTRUCTION

logger = logging.getLogger(__name__)


def markdown_to_html(text: str) -> str:
    """Convert simple Markdown to HTML for Telegram"""
    # Bold: **text** (must be greedy to avoid conflicts)
    text = re.sub(r'\*\*([^\*]+?)\*\*', r'<b>\1</b>', text)

    # Italic: *text* (only single asterisk, not double)
    # Must ensure it's not ** and not at word boundaries incorrectly
    text = re.sub(r'(?<!\*)\*([^\*\n]+?)\*(?!\*)', r'<i>\1</i>', text)

    # Code: `text`
    text = re.sub(r'`([^`]+?)`', r'de>\1</code>', text)

    return text


class GeminiHandler:
    """Handler for Gemini AI interactions"""

    def __init__(self, mcp_manager):
        self.client = genai.Client(api_key=GOOGLE_API_KEY)
        self.mcp_manager = mcp_manager
        self.user_sessions = {}

    def get_or_create_session(self, user_id: int):
        """Get or create chat session"""
        if user_id not in self.user_sessions:
            logger.info(f"Creating new session for user {user_id}")
            self.user_sessions[user_id] = self.client.chats.create(
                model='gemini-2.0-flash-exp',
                config=types.GenerateContentConfig(
                    tools=GEMINI_TOOLS,
                    temperature=0.3,
                    system_instruction=SYSTEM_INSTRUCTION
                )
            )
        return self.user_sessions[user_id]

    def delete_session(self, user_id: int):
        """Delete user session"""
        if user_id in self.user_sessions:
            del self.user_sessions[user_id]
            return True
        return False

    async def process_message(self, user_message: str, user_id: int) -> str:
        """Process message with Gemini"""
        try:
            chat = self.get_or_create_session(user_id)
            response = chat.send_message(user_message)

            max_iterations = 3
            iteration = 0

            while iteration < max_iterations:
                iteration += 1

                function_calls = []
                for part in response.candidates[0].content.parts:
                    if hasattr(part, 'function_call') and part.function_call:
                        function_calls.append(part.function_call)

                if not function_calls:
                    break

                # Execute tools via MCP
                function_responses = []
                for fc in function_calls:
                    logger.info(f"🔧 Gemini calling: {fc.name}")
                    result = await self.mcp_manager.call_tool(
                        'stock-info' if fc.name == 'get_stock_info' else 'news',
                        fc.name,
                        dict(fc.args)
                    )
                    function_responses.append(
                        types.Part(
                            function_response=types.FunctionResponse(
                                name=fc.name,
                                response=result
                            )
                        )
                    )

                logger.info(f"Executed {len(function_calls)} tools via MCP")
                response = chat.send_message(function_responses)

            return response.text

        except Exception as e:
            logger.error(f"Gemini error: {e}")
            import traceback
            traceback.print_exc()
            return "Xin lỗi, tôi gặp lỗi khi xử lý yêu cầu của bạn."
