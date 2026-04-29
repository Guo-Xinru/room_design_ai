from abc import ABC, abstractmethod


class ImageGenerator(ABC):
    @abstractmethod
    def generate(self, prompt: str, room_image: bytes | None = None) -> str:
        """Returns image URL, base64 string, or [PREVIEW] text description."""
