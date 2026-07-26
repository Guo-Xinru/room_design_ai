"""Go/no-go probe: can local Ollama models drive the search_furniture /
emit_design_response tool-use flow well enough to be a candidate backend?

Not an eval — no scoring, no eval harness. Runs 4 hand-built probes against
each of the four local models and prints the raw response (stop_reason, any
text, any tool_use block with its name and parsed input) so it can be read
and judged by eye. Probe 4 is the most important one: it hand-builds a
history where search_furniture has already been called and answered, then
checks whether the model calls emit_design_response to close out the turn —
the tool-enforced schema this project switched to specifically to avoid
free-text JSON parsing failures (see conversation.py) — rather than falling
back to writing JSON as plain text.

Usage:
    uv run python scripts/probe_local_llm.py
"""

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run directly as a script, not -m

from backend.chatcore.conversation import SYSTEM_PROMPT
from backend.chatcore.llm_client import LLMResponse, ToolUseBlock
from backend.chatcore.ollama_client import OllamaClient
from backend.chatcore.tools import EMIT_DESIGN_RESPONSE_TOOL, SEARCH_FURNITURE_TOOL

MODELS = ["gemma4:e2b", "gemma4:e4b", "lfm2.5:latest", "qwen3.5:0.8b"]
TOOLS = [SEARCH_FURNITURE_TOOL, EMIT_DESIGN_RESPONSE_TOOL]


def describe_response(response: LLMResponse) -> None:
    print(f"  stop_reason: {response.stop_reason}")
    if not response.content:
        print("  (empty content)")
    for block in response.content:
        if block.type == "text":
            print(f"  [text] {block.text[:400]!r}")
        elif block.type == "tool_use":
            print(f"  [tool_use] name={block.name!r}")
            print(f"    input (parsed dict): {block.input!r}")


def probe_1_should_search(client: OllamaClient) -> LLMResponse:
    messages = []
    client.add_user_message(messages, "推荐一个放书的柜子")
    return client.chat(messages, system=SYSTEM_PROMPT, tools=TOOLS)


def probe_2_should_not_search(client: OllamaClient) -> LLMResponse:
    messages = []
    client.add_user_message(messages, "你好")
    return client.chat(messages, system=SYSTEM_PROMPT, tools=TOOLS)


def probe_3_price_param(client: OllamaClient) -> LLMResponse:
    messages = []
    client.add_user_message(messages, "预算 100 以内的餐椅")
    return client.chat(messages, system=SYSTEM_PROMPT, tools=TOOLS)


def probe_4_emit_after_tool_result(client: OllamaClient) -> LLMResponse:
    messages = []
    client.add_user_message(messages, "推荐一个放书的柜子")

    # Hand-built: pretend the model already called search_furniture and got
    # results back, without actually depending on a live search_furniture
    # call — this probe is only about what happens *after* the tool_result.
    fake_call = LLMResponse(
        content=[
            ToolUseBlock(
                id="probe_call_1",
                name="search_furniture",
                input={"query": "bookcase shelf storage unit", "max_price": None, "category": "Bookcases & shelving units"},
            )
        ],
        stop_reason="tool_use",
    )
    client.add_assistant_message(messages, fake_call)

    fake_results = json.dumps([
        {"name": "BILLY", "category": "Bookcases & shelving units", "price": 95.0,
         "short_description": "Bookcase, 40x28x106 cm white", "relevance_score": 0.41},
        {"name": "LAIVA", "category": "Bookcases & shelving units", "price": 85.0,
         "short_description": "Bookcase, 62x165 cm black-brown", "relevance_score": 0.35},
    ])
    client.add_user_message(messages, [{"type": "tool_result", "tool_use_id": "probe_call_1", "content": fake_results}])

    return client.chat(messages, system=SYSTEM_PROMPT, tools=TOOLS)


PROBES = [
    ("probe1_should_search", probe_1_should_search),
    ("probe2_should_not_search", probe_2_should_not_search),
    ("probe3_price_param", probe_3_price_param),
    ("probe4_emit_after_tool_result", probe_4_emit_after_tool_result),
]


def main():
    for model in MODELS:
        print(f"\n{'=' * 70}\nMODEL: {model}\n{'=' * 70}")
        client = OllamaClient(model=model)

        for probe_name, probe_fn in PROBES:
            print(f"\n--- {probe_name} ---")
            try:
                response = probe_fn(client)
                describe_response(response)
            except Exception as exc:
                print(f"  ERROR: {type(exc).__name__}: {exc}")

    print("\n\nDone — review the printed output above to fill in the pass/fail/partial matrix.")


if __name__ == "__main__":
    main()
