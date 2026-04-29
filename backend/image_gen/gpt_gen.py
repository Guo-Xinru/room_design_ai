from backend.image_gen.base import ImageGenerator

# TODO: implement with GPT Image 2 via openai.images.generate()
# Reference: https://platform.openai.com/docs/guides/image-generation


class GPTImageGenerator(ImageGenerator):
    def generate(self, prompt: str, room_image: bytes | None = None) -> str:
        raise NotImplementedError("GPT Image 2 not yet configured")
