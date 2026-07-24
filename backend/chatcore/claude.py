from anthropic import Anthropic
from anthropic.types import Message


class Claude:
    def __init__(self, model: str):
        self.client = Anthropic()
        self.model = model

    def add_user_message(self, messages: list, message):
        messages.append({
            "role": "user",
            "content": message.content if isinstance(message, Message) else message,
        })

    def add_assistant_message(self, messages: list, message):
        messages.append({
            "role": "assistant",
            "content": message.content if isinstance(message, Message) else message,
        })

    def text_from_message(self, message: Message) -> str:
        return "\n".join(
            block.text for block in message.content if block.type == "text"
        )

    def chat(
        self,
        messages: list,
        system: str | None = None,
        temperature: float = 1.0,
        tools: list[dict] | None = None,
        tool_choice: dict | None = None,
    ) -> Message:
        params = {
            "model": self.model,
            "max_tokens": 4096,
            "messages": messages,
            "temperature": temperature,
        }
        if system:
            params["system"] = system
        if tools:
            params["tools"] = tools
        if tool_choice:
            params["tool_choice"] = tool_choice
        return self.client.messages.create(**params)
