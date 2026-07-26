from backend.image_gen.base import ImageGenerator


class StubImageGenerator(ImageGenerator):
    """No-op image generator used while the visual module is disabled.

    Returns a placeholder string instead of calling any image-generation API,
    so the chat/tool-use pipeline keeps working end-to-end without needing
    GPT Image 2 or Claude vision credentials configured.
    """

    def generate(self, prompt: str, room_image: bytes | None = None) -> str:
        return "[image generation disabled]"
