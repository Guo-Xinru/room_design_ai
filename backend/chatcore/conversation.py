import json

from anthropic.types import MessageParam

from backend.chatcore.claude import Claude
from backend.chatcore.schemas import DesignResponse

SYSTEM_PROMPT = """You are an AI interior design assistant. Help users design and furnish their rooms.

Always respond with valid JSON matching this exact structure:
{
    "furniture_recommendations": [
        {"name": "...", "description": "...", "reason": "..."}
    ],
    "layout_suggestions": "...",
    "image_prompt": "...",
    "response_text": "..."
}

Fields:
- furniture_recommendations: list of suggested furniture pieces with name, description, and why it fits
- layout_suggestions: spatial arrangement and flow advice
- image_prompt: vivid English prompt for image generation, describing the final room scene
- response_text: friendly natural language reply to show the user

Respond ONLY with the JSON object, no markdown fences or extra text."""


class ConversationService:
    def __init__(self, claude: Claude):
        self.claude = claude
        self.messages: list[MessageParam] = []

    def chat(self, user_message: str) -> DesignResponse:
        self.claude.add_user_message(self.messages, user_message)

        response = self.claude.chat(
            messages=self.messages,
            system=SYSTEM_PROMPT,
        )

        self.claude.add_assistant_message(self.messages, response)

        text = self.claude.text_from_message(response)
        return DesignResponse(**json.loads(text))

    def clear(self):
        self.messages = []
