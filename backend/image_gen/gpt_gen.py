import io

from openai import OpenAI

from backend.image_gen.base import ImageGenerator


class GPTImageGenerator(ImageGenerator):
    def __init__(self):
        self._client = OpenAI()

    def generate(self, prompt: str, room_image: bytes | None = None) -> str:
        if room_image:
            response = self._client.images.edit(
                model="gpt-image-1",
                image=("room.png", io.BytesIO(room_image), "image/png"),
                prompt=prompt,
                size="1024x1024",
            )
        else:
            response = self._client.images.generate(
                model="gpt-image-1",
                prompt=prompt,
                size="1024x1024",
            )

        b64 = response.data[0].b64_json
        if b64:
            return f"data:image/png;base64,{b64}"
        return response.data[0].url or ""
