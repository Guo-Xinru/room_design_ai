import os

from anthropic import Anthropic

from backend.image_gen.base import ImageGenerator


class ClaudeImageGenerator(ImageGenerator):
    def __init__(self):
        self._client = Anthropic()
        self._model = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

    def generate(self, prompt: str, room_image: bytes | None = None) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": (
                        "Describe in vivid detail the interior design scene based on this prompt. "
                        "Paint a picture with words — materials, colors, lighting, spatial arrangement.\n\n"
                        f"Prompt: {prompt}"
                    ),
                }
            ],
        )
        text = "\n".join(
            block.text for block in response.content if block.type == "text"
        )
        return f"[PREVIEW] {text}"
