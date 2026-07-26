"""LLMClient implementation for locally-hosted Ollama models.

Talks to Ollama's OpenAI-compatible endpoint through the openai SDK (never
hand-rolled HTTP) and converts between OpenAI's chat-completions wire format
and the tools.py tool schemas / the unified response shape defined in
llm_client.py. See llm_client.py's module docstring for what is and isn't
unified across backends.
"""

import json

from openai import OpenAI

from backend.chatcore.llm_client import LLMResponse, TextBlock, ToolUseBlock

OLLAMA_BASE_URL = "http://localhost:11434/v1"

# The openai SDK requires a non-empty api_key even though Ollama's local
# server doesn't check it.
_UNUSED_API_KEY = "ollama"


def _to_openai_tool(tool: dict) -> dict:
    """Convert one of tools.py's Anthropic-shaped tool defs to OpenAI's
    function-calling format. tools.py stays the single source of truth for
    tool definitions; no second copy of the schemas is maintained here."""
    return {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool["description"],
            "parameters": tool["input_schema"],
        },
    }


def _to_openai_tool_choice(tool_choice: dict | None):
    if tool_choice is None:
        return None
    if tool_choice.get("type") == "tool":
        return {"type": "function", "function": {"name": tool_choice["name"]}}
    return tool_choice.get("type", "auto")


class OllamaClient:
    def __init__(self, model: str, base_url: str = OLLAMA_BASE_URL):
        self.client = OpenAI(base_url=base_url, api_key=_UNUSED_API_KEY)
        self.model = model

    def add_user_message(self, messages: list, message) -> None:
        # Anthropic-shaped tool_result batches (what conversation.py builds
        # after executing a tool call) look like a list of
        # {"type": "tool_result", "tool_use_id": ..., "content": ...} dicts.
        # OpenAI has no equivalent bundled-into-one-user-turn shape: each
        # result is its own role="tool" message keyed by tool_call_id.
        if isinstance(message, list) and message and isinstance(message[0], dict) and message[0].get("type") == "tool_result":
            for result in message:
                messages.append({
                    "role": "tool",
                    "tool_call_id": result["tool_use_id"],
                    "content": result["content"],
                })
            return
        messages.append({"role": "user", "content": message})

    def add_assistant_message(self, messages: list, message: LLMResponse) -> None:
        text = "\n".join(block.text for block in message.content if block.type == "text")
        tool_use_blocks = [block for block in message.content if block.type == "tool_use"]

        # Empty string, not None: an assistant message with content=None and no
        # tool_calls is rejected by Ollama (400 "invalid message content type:
        # <nil>"), and a None content also breaks conversation.py's compression
        # (_extract_text iterates content). "" is valid in both cases and is a
        # no-op when tool_calls are present.
        entry = {"role": "assistant", "content": text or ""}
        if tool_use_blocks:
            entry["tool_calls"] = [
                {
                    "id": block.id,
                    "type": "function",
                    "function": {"name": block.name, "arguments": json.dumps(block.input)},
                }
                for block in tool_use_blocks
            ]
        messages.append(entry)

    def text_from_message(self, message: LLMResponse) -> str:
        return "\n".join(block.text for block in message.content if block.type == "text")

    def chat(
        self,
        messages: list,
        system: str | None = None,
        temperature: float = 1.0,
        tools: list[dict] | None = None,
        tool_choice: dict | None = None,
    ) -> LLMResponse:
        api_messages = ([{"role": "system", "content": system}] if system else []) + list(messages)

        params = {
            "model": self.model,
            "messages": api_messages,
            "temperature": temperature,
            "max_tokens": 4096,
        }
        if tools:
            params["tools"] = [_to_openai_tool(t) for t in tools]
        converted_choice = _to_openai_tool_choice(tool_choice)
        if converted_choice is not None:
            params["tool_choice"] = converted_choice

        completion = self.client.chat.completions.create(**params)
        message = completion.choices[0].message

        content: list = []
        if message.content:
            content.append(TextBlock(text=message.content))
        for tool_call in message.tool_calls or []:
            try:
                arguments = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                arguments = {}
            content.append(ToolUseBlock(id=tool_call.id, name=tool_call.function.name, input=arguments))

        stop_reason = "tool_use" if message.tool_calls else "end_turn"
        return LLMResponse(content=content, stop_reason=stop_reason)
