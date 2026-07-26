"""Provider-agnostic LLM client abstraction.

Two implementations satisfy the same structural interface (`LLMClient` below,
a `Protocol` — Python checks it by shape, not inheritance):
  - `AnthropicClient` (backend.chatcore.claude.Claude, aliased here): wraps
    the existing Anthropic SDK logic unchanged.
  - `OllamaClient` (backend.chatcore.ollama_client.OllamaClient): talks to a
    local Ollama server through its OpenAI-compatible endpoint.

`chat()` returns a response shaped like `anthropic.types.Message` — a
`.content` list of blocks, each with a `.type` of "text" (with `.text`) or
"tool_use" (with `.id`/`.name`/`.input`, `.input` always a plain dict), plus a
top-level `.stop_reason` ("tool_use" when a tool_use block is present, an
end-of-turn reason otherwise). `AnthropicClient.chat()` returns the real
`anthropic.types.Message` object, which already has exactly this shape, so no
wrapping is needed on that side. `OllamaClient.chat()` builds `LLMResponse`/
`TextBlock`/`ToolUseBlock` below to match it. Because both sides expose the
same shape, backend.chatcore.conversation's tool-use loop (which reads
`response.content`/`response.stop_reason`/`block.type`/`.name`/`.input`/`.id`
directly) needs no changes to work against either client.

Known limitation: this unifies the *response* shape, not the *message-history
wire format*. Anthropic's tool_use/tool_result message structure and OpenAI's
tool_calls/role="tool" structure are genuinely different on the wire.
OllamaClient's add_user_message/add_assistant_message do the necessary
conversion so a hand-built conversation (as used by scripts/probe_local_llm.py)
round-trips correctly, but this was only exercised via direct client calls,
not by routing a live ConversationService session through OllamaClient — that
would be a reasonable next step but is outside this probe-only task's scope.
"""

import os
from dataclasses import dataclass
from typing import Literal, Protocol, Union

from backend.chatcore.claude import Claude as AnthropicClient

DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-4-6",
    "ollama": "lfm2.5",
}


@dataclass
class TextBlock:
    text: str
    type: Literal["text"] = "text"


@dataclass
class ToolUseBlock:
    id: str
    name: str
    input: dict
    type: Literal["tool_use"] = "tool_use"


ContentBlock = Union[TextBlock, ToolUseBlock]


@dataclass
class LLMResponse:
    content: list[ContentBlock]
    stop_reason: str


class LLMClient(Protocol):
    def add_user_message(self, messages: list, message) -> None: ...

    def add_assistant_message(self, messages: list, message) -> None: ...

    def text_from_message(self, message) -> str: ...

    def chat(
        self,
        messages: list,
        system: str | None = None,
        temperature: float = 1.0,
        tools: list[dict] | None = None,
        tool_choice: dict | None = None,
    ) -> LLMResponse: ...


def get_llm_client(model: str | None = None, backend: str | None = None) -> LLMClient:
    """Build an LLM client. `backend` selects the provider ("anthropic" or
    "ollama"); when omitted it falls back to the LLM_BACKEND env var (default
    "anthropic"), preserving existing env-driven callers. `model` likewise falls
    back to LLM_MODEL and then a per-backend default. The explicit `backend`
    argument lets a caller route a single request to a specific provider
    (e.g. per-request model selection) without mutating process-global env."""
    backend = backend or os.getenv("LLM_BACKEND", "anthropic")
    resolved_model = model or os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(backend, DEFAULT_MODELS["anthropic"])

    if backend == "ollama":
        from backend.chatcore.ollama_client import OllamaClient
        return OllamaClient(model=resolved_model)
    return AnthropicClient(model=resolved_model)
