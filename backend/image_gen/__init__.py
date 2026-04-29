import os

from .claude_gen import ClaudeImageGenerator
from .gpt_gen import GPTImageGenerator


def get_image_generator():
    backend = os.getenv("IMAGE_BACKEND", "claude")
    if backend == "gpt":
        return GPTImageGenerator()
    return ClaudeImageGenerator()
