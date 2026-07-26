import os

from .claude_gen import ClaudeImageGenerator
from .gpt_gen import GPTImageGenerator
from .stub_gen import StubImageGenerator


def get_image_generator():
    # Defaults to disabled: the project is moving to a local-LLM backend for
    # the chat/tool-use pipeline, and the visual module isn't part of that —
    # set IMAGE_BACKEND=gpt or =claude to opt back in.
    backend = os.getenv("IMAGE_BACKEND", "disabled")
    if backend == "gpt":
        return GPTImageGenerator()
    if backend == "claude":
        return ClaudeImageGenerator()
    return StubImageGenerator()
