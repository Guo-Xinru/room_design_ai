import json

from anthropic.types import Message, MessageParam
from pydantic import ValidationError

from backend.chatcore.claude import Claude
from backend.chatcore.schemas import DesignResponse, ToolCallRecord
from backend.chatcore.tools import (
    EMIT_DESIGN_RESPONSE_TOOL,
    EMIT_DESIGN_RESPONSE_TOOL_NAME,
    SEARCH_FURNITURE_TOOL,
    build_search_text,
)

SYSTEM_PROMPT = """You are an AI interior design assistant. Help users design and furnish their rooms.

You have two tools:
- `search_furniture`: searches a real IKEA product database. Use it whenever the user is looking
  for, asking about, or wants a recommendation for a specific piece of furniture. Do not use it
  when they're discussing something already recommended earlier in the conversation, making small
  talk, or asking about a design concept or style in the abstract. See the tool's own description
  for the full guidance, including how to handle requests that imply several distinct pieces.
- `emit_design_response`: delivers your finished answer to the user. This is the ONLY way to
  return a result — never write your final answer as plain text or JSON in a text block. Once you
  have everything you need (whether or not you searched), call `emit_design_response` exactly
  once as your last action for the turn."""

COMPRESSION_PROMPT = """Summarize the following interior design consultation conversation.
Capture all key details: room dimensions and style, user preferences,
furniture recommendations made, and layout decisions agreed upon.
Be concise but complete — this summary will replace the full conversation history.

Conversation:
{conversation}"""

# Safety cap on tool-use round trips within a single chat() call, so a
# confused model can't loop indefinitely on "configure my whole apartment".
MAX_TOOL_ITERATIONS = 5

# Tokens weaker (local) models emit as a stringified null instead of a real
# JSON null in tool arguments — normalized to None so they aren't taken
# literally as a price/category value.
_NULL_LIKE = {"", "none", "null", "nil", "n/a", "undefined"}


def _coerce_price(value) -> float | None:
    """Coerce a model-supplied max_price into a float or None. Weaker models
    hand back malformed values here — the string "None" instead of JSON null,
    a numeric string, or garbage — and feeding those straight into
    ToolCallRecord raises a ValidationError that would crash the whole turn.
    Anything non-numeric degrades to None (no price bound) rather than raising."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.lower() in _NULL_LIKE:
            return None
        try:
            return float(stripped)
        except ValueError:
            return None
    return None


def _coerce_optional_str(value) -> str | None:
    """Coerce a model-supplied optional string arg (e.g. category) to a real
    str or None, mapping stringified nulls to None so they don't get taken
    literally (e.g. the word 'None' folded into the search text)."""
    if value is None:
        return None
    text = value if isinstance(value, str) else str(value)
    if text.strip().lower() in _NULL_LIKE:
        return None
    return text


def _coerce_str(value) -> str:
    """Coerce a model-supplied required string arg (e.g. query) to a str, so a
    non-string never reaches str.join in build_search_text or ToolCallRecord's
    str field."""
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


class ConversationService:
    def __init__(self, claude: Claude, retriever=None, compression_threshold: int = 10):
        self.claude = claude
        self.retriever = retriever
        self.compression_threshold = compression_threshold
        self.messages: list[MessageParam] = []
        self.api_call_count = 0

    def chat(self, user_message: str) -> DesignResponse:
        self.claude.add_user_message(self.messages, user_message)
        result = self._run_agentic_turn()

        if len(self.messages) >= self.compression_threshold:
            self._compress()

        return result

    def _run_agentic_turn(self) -> DesignResponse:
        tools = self._available_tools()
        tool_calls: list[ToolCallRecord] = []
        response = self._call_claude(tools)

        iterations = 0
        while iterations < MAX_TOOL_ITERATIONS:
            emit_block = self._find_tool_use(response, EMIT_DESIGN_RESPONSE_TOOL_NAME)
            if emit_block is not None:
                tool_calls.extend(self._resolve_tool_use(response))
                return self._build_response(response, emit_block, tool_calls)

            new_calls = self._resolve_tool_use(response)
            if new_calls:
                tool_calls.extend(new_calls)
            else:
                # Model replied with plain text and called neither tool, so
                # _resolve_tool_use had nothing to reply to — messages would
                # otherwise be left ending on this assistant turn, and the API
                # rejects the next call unless it ends on a user turn. Nudge
                # explicitly instead, which both restores that invariant and
                # gives the model an explicit push toward the required tool.
                self.claude.add_user_message(
                    self.messages, "Please call emit_design_response now with your final answer."
                )
            iterations += 1
            if iterations >= MAX_TOOL_ITERATIONS:
                break
            response = self._call_claude(tools)

        # Either hit the iteration cap, or the model stopped without calling
        # emit_design_response. Every response reaching this point has already
        # had its tool_use blocks resolved above, so it's safe to send one more
        # message now: force emit_design_response as the only option so we get
        # schema-valid structured output instead of hoping for free-text JSON.
        response = self._call_claude(
            tools=[EMIT_DESIGN_RESPONSE_TOOL],
            tool_choice={"type": "tool", "name": EMIT_DESIGN_RESPONSE_TOOL_NAME},
        )
        emit_block = self._find_tool_use(response, EMIT_DESIGN_RESPONSE_TOOL_NAME)
        tool_calls.extend(self._resolve_tool_use(response))
        return self._build_response(response, emit_block, tool_calls)

    def _available_tools(self) -> list[dict]:
        if self.retriever is None:
            return [EMIT_DESIGN_RESPONSE_TOOL]
        return [SEARCH_FURNITURE_TOOL, EMIT_DESIGN_RESPONSE_TOOL]

    def _call_claude(self, tools: list[dict] | None, tool_choice: dict | None = None) -> Message:
        response = self.claude.chat(messages=self.messages, system=SYSTEM_PROMPT, tools=tools, tool_choice=tool_choice)
        self.claude.add_assistant_message(self.messages, response)
        self.api_call_count += 1
        return response

    def _find_tool_use(self, response: Message, name: str):
        for block in response.content:
            if block.type == "tool_use" and block.name == name:
                return block
        return None

    def _resolve_tool_use(self, response: Message) -> list[ToolCallRecord]:
        """Execute search_furniture calls and reply to every tool_use block in
        `response` (search_furniture and/or emit_design_response) with a
        tool_result, so the conversation history stays valid for the next
        Claude call — whether that's later in this same turn, or a future
        turn in this session. No-ops (returns an empty list, appends nothing)
        if `response` has no tool_use blocks at all."""
        records = []
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            if block.name == "search_furniture":
                results, record = self._search_furniture(block.input)
                records.append(record)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(results),
                })
            elif block.name == EMIT_DESIGN_RESPONSE_TOOL_NAME:
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": "Delivered to user.",
                })
        if tool_results:
            self.claude.add_user_message(self.messages, tool_results)
        return records

    def _search_furniture(self, tool_input: dict) -> tuple[list[dict], ToolCallRecord]:
        # Coerce every field before it reaches build_search_text / ToolCallRecord:
        # weaker local models supply malformed tool args (a stringified "None"
        # for max_price, a non-string query/category), and an unguarded value
        # here raises out of the agentic turn (→ 500) instead of degrading.
        query = _coerce_str(tool_input.get("query", ""))
        max_price = _coerce_price(tool_input.get("max_price"))
        category = _coerce_optional_str(tool_input.get("category"))

        search_text = build_search_text(query, max_price, category)
        results = self.retriever.search(search_text, n_results=5)

        record = ToolCallRecord(query=query, max_price=max_price, category=category, result_count=len(results))
        return results, record

    def _build_response(self, response: Message, emit_block, tool_calls: list[ToolCallRecord]) -> DesignResponse:
        if emit_block is not None:
            try:
                return DesignResponse(tool_calls=tool_calls, **emit_block.input)
            except ValidationError:
                pass  # fall through to the text-based fallback below

        # Last resort: the model never called emit_design_response (even under
        # a forced tool_choice) or its arguments didn't validate against
        # DesignResponse. Try the legacy free-text JSON path, and if that also
        # fails, wrap whatever text is there as response_text with everything
        # else empty. Either way this is marked used_fallback=True and must
        # never raise, so a formatting hiccup can't turn into a 500.
        text = self.claude.text_from_message(response)
        try:
            return DesignResponse(tool_calls=tool_calls, used_fallback=True, **json.loads(self._strip_fences(text)))
        except (json.JSONDecodeError, ValidationError):
            return DesignResponse(
                furniture_recommendations=[],
                layout_suggestions="",
                image_prompt="",
                response_text=text.strip() or "I wasn't able to format a structured response — please try rephrasing.",
                tool_calls=tool_calls,
                used_fallback=True,
            )

    def _compress(self):
        lines = []
        for msg in self.messages:
            role = msg["role"].capitalize()
            lines.append(f"{role}: {self._extract_text(msg['content'])}")

        summary_messages = [
            {"role": "user", "content": COMPRESSION_PROMPT.format(conversation="\n\n".join(lines))}
        ]
        summary_response = self.claude.chat(messages=summary_messages)
        self.api_call_count += 1
        summary = self.claude.text_from_message(summary_response)

        self.messages = [
            {"role": "user", "content": f"[Conversation summary]\n{summary}"},
            {"role": "assistant", "content": "Understood, continuing our design consultation from the summary."},
        ]

    def _strip_fences(self, text: str) -> str:
        # Retained as the legacy fallback path (see _build_response): extracts
        # the outermost {...} object regardless of any leading prose sentence
        # and/or ```json fence wrapping it.
        text = text.strip()
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start : end + 1]
        return text

    def _extract_text(self, content) -> str:
        """Render any message content (plain string, SDK content blocks, or the
        plain tool_result dicts we construct ourselves) as readable text for the
        compression summary — tool_use/tool_result pairs are always compressed
        together since they're never split across messages to begin with."""
        if isinstance(content, str):
            return content
        parts = []
        for block in content:
            block_type = block.type if hasattr(block, "type") else block.get("type")
            if block_type == "text":
                parts.append(block.text if hasattr(block, "text") else block["text"])
            elif block_type == "tool_use":
                name = block.name if hasattr(block, "name") else block["name"]
                tool_input = block.input if hasattr(block, "input") else block["input"]
                parts.append(f"[called {name}({tool_input})]")
            elif block_type == "tool_result":
                result_content = block["content"] if isinstance(block, dict) else getattr(block, "content", "")
                parts.append(f"[tool result: {result_content}]")
        return "\n".join(parts)

    def add_image_result(self, furniture_name: str, image_prompt: str) -> None:
        self.messages.extend([
            {
                "role": "user",
                "content": (
                    f"[Room preview image generated for '{furniture_name}'. "
                    f"Scene: {image_prompt[:200]}]"
                ),
            },
            {
                "role": "assistant",
                "content": "The room preview image has been generated and added to our design context.",
            },
        ])

    def clear(self):
        self.messages = []
