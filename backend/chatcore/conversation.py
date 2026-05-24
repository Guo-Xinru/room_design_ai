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

COMPRESSION_PROMPT = """Summarize the following interior design consultation conversation.
Capture all key details: room dimensions and style, user preferences,
furniture recommendations made, and layout decisions agreed upon.
Be concise but complete — this summary will replace the full conversation history.

Conversation:
{conversation}"""


class ConversationService:
    def __init__(self, claude: Claude, compression_threshold: int = 10):
        self.claude = claude
        self.compression_threshold = compression_threshold
        self.messages: list[MessageParam] = []

    def chat(self, user_message: str, furniture_context: list[dict] | None = None) -> DesignResponse:
        if furniture_context:
            user_message = (
                f"Relevant furniture from IKEA database:\n"
                f"{json.dumps(furniture_context, indent=2)}\n\n"
                f"User message: {user_message}"
            )
        self.claude.add_user_message(self.messages, user_message)

        response = self.claude.chat(
            messages=self.messages,
            system=SYSTEM_PROMPT,
        )

        self.claude.add_assistant_message(self.messages, response)

        text = self.claude.text_from_message(response)
        text = self._strip_fences(text)

        if len(self.messages) >= self.compression_threshold:
            self._compress()

        return DesignResponse(**json.loads(text))

    def _compress(self):
        lines = []
        for msg in self.messages:
            role = msg["role"].capitalize()
            lines.append(f"{role}: {self._extract_text(msg['content'])}")

        summary_messages = [
            {"role": "user", "content": COMPRESSION_PROMPT.format(conversation="\n\n".join(lines))}
        ]
        summary_response = self.claude.chat(messages=summary_messages)
        summary = self.claude.text_from_message(summary_response)

        self.messages = [
            {"role": "user", "content": f"[Conversation summary]\n{summary}"},
            {"role": "assistant", "content": "Understood, continuing our design consultation from the summary."},
        ]

    def _strip_fences(self, text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
            text = text.rsplit("```", 1)[0]
        return text.strip()

    def _extract_text(self, content) -> str:
        if isinstance(content, str):
            return content
        return "\n".join(block.text for block in content if block.type == "text")

    def add_image_result(self, furniture_name: str, image_prompt: str) -> None:
        self.messages.extend([
            {
                "role": "user",
                "content": (
                    f"[Room preview image generated for '{furniture_name}'. "
                    f"Scene: {image_prompt[:200]}]"
                ),
            },
            {
                "role": "assistant",
                "content": "The room preview image has been generated and added to our design context.",
            },
        ])

    def clear(self):
        self.messages = []
