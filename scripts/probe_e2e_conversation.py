"""End-to-end integration probe: drive the REAL ConversationService with the
Ollama backend across realistic multi-turn conversations.

Unlike scripts/probe_local_llm.py — which hand-builds message histories and
calls OllamaClient directly — this script routes a live ConversationService
session (real agentic tool loop, real search_furniture retrieval, real history
compression) through the Ollama backend. The goal is NOT to score models; it is
to exercise the integration layer end to end and surface two DISTINCT classes
of problem:

  (a) model-capability problems: a small model deciding badly, hallucinating
      attributes, or never closing out the turn. Recorded as-is, not "fixed".
  (b) integration-layer bugs: our own format-conversion / agentic-loop /
      compression code misbehaving (e.g. splitting a tool_use/tool_result pair,
      an illegal OpenAI message line, a compression path that crashes on the
      OpenAI wire format). These are the ones worth fixing.

To see the full agentic call sequence without modifying conversation.py, the
ConversationService is given a RecordingClient that wraps the real OllamaClient:
it transparently delegates every LLMClient method but records each chat() call
(the tools offered, whether tool_choice was forced, and the response blocks).
"Forced tool_choice was used" is exactly the signal that the turn hit
MAX_TOOL_ITERATIONS and fell back to the forced emit_design_response call in
conversation.py, rather than the model closing out on its own.

Usage:
    uv run python scripts/probe_e2e_conversation.py
    uv run python scripts/probe_e2e_conversation.py --models gemma4:e2b lfm2.5:latest
"""

import argparse
import os
import sys
import traceback
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run directly as a script, not -m

# Route the ConversationService through Ollama, never Anthropic. Set before the
# factory below is called; no Anthropic client is constructed anywhere here.
os.environ["LLM_BACKEND"] = "ollama"

from backend.chatcore.conversation import ConversationService  # noqa: E402
from backend.chatcore.llm_client import get_llm_client  # noqa: E402

MODELS = ["gemma4:e2b", "gemma4:e4b", "lfm2.5:latest", "qwen3.5:0.8b"]

COMPRESSION_THRESHOLD = 10


# --------------------------------------------------------------------------- #
# Recording wrapper: transparent LLMClient proxy that logs every chat() call.
# --------------------------------------------------------------------------- #
class RecordingClient:
    """Delegates the whole LLMClient interface to `inner`, but records each
    chat() call so the full agentic call sequence can be inspected afterwards.

    Only chat() is intercepted; add_user_message / add_assistant_message /
    text_from_message pass straight through via __getattr__, so this stays a
    faithful stand-in for the real client from ConversationService's point of
    view — the integration path under test is unchanged."""

    def __init__(self, inner):
        self.inner = inner
        self.events: list[dict] = []

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def chat(self, messages, system=None, temperature=1.0, tools=None, tool_choice=None):
        response = self.inner.chat(
            messages, system=system, temperature=temperature, tools=tools, tool_choice=tool_choice
        )
        blocks = []
        for block in response.content:
            if block.type == "text":
                blocks.append(("text", None, block.text))
            elif block.type == "tool_use":
                blocks.append(("tool_use", block.name, block.input))
        self.events.append({
            "tool_choice_forced": tool_choice is not None,
            "tools_offered": [t["name"] for t in (tools or [])],
            "stop_reason": response.stop_reason,
            "blocks": blocks,
        })
        return response


def _search_calls(events: list[dict]) -> list[dict]:
    """Every search_furniture tool_use across the given events, with its args."""
    calls = []
    for event in events:
        for kind, name, payload in event["blocks"]:
            if kind == "tool_use" and name == "search_furniture":
                calls.append(payload)
    return calls


def _emitted_naturally(events: list[dict]) -> bool:
    """True if emit_design_response was called in a NON-forced chat call — i.e.
    the model closed the turn itself rather than being forced into it."""
    for event in events:
        if event["tool_choice_forced"]:
            continue
        for kind, name, _ in event["blocks"]:
            if kind == "tool_use" and name == "emit_design_response":
                return True
    return False


def _forced_fallback_used(events: list[dict]) -> bool:
    return any(event["tool_choice_forced"] for event in events)


def dump_wire(messages: list, indent: str = "    ") -> None:
    """Compact view of the OpenAI-wire history as ConversationService holds it,
    for diagnosing which message the Ollama server / our own code choked on.
    Shows content type (str / None / list) since a None content is the prime
    suspect for both the _compress TypeError and the 400 'nil content'."""
    print(f"{indent}--- wire history ({len(messages)} messages) ---")
    for i, msg in enumerate(messages):
        content = msg.get("content")
        ctype = type(content).__name__ if content is not None else "None"
        clen = len(content) if isinstance(content, (str, list)) else "-"
        extra = ""
        if "tool_calls" in msg:
            names = [tc["function"]["name"] for tc in msg["tool_calls"]]
            extra += f" tool_calls={names}"
        if "tool_call_id" in msg:
            extra += f" tool_call_id={msg['tool_call_id']}"
        print(f"{indent}  [{i}] role={msg.get('role'):<9} content={ctype}(len={clen}){extra}")


def print_call_sequence(events: list[dict], indent: str = "    ") -> None:
    for i, event in enumerate(events, start=1):
        marker = " [FORCED emit]" if event["tool_choice_forced"] else ""
        offered = ",".join(event["tools_offered"]) or "-"
        print(f"{indent}step {i} (offered: {offered}, stop={event['stop_reason']}){marker}")
        if not event["blocks"]:
            print(f"{indent}  (empty content)")
        for kind, name, payload in event["blocks"]:
            if kind == "text":
                snippet = payload.strip().replace("\n", " ")
                print(f"{indent}  [text] {snippet[:200]!r}")
            else:
                print(f"{indent}  [tool_use] {name} {payload!r}")


# --------------------------------------------------------------------------- #
# Scenarios
# --------------------------------------------------------------------------- #
def scenario_a(make_service) -> dict:
    """Multiple retrievals, then a correct close-out (the most important case)."""
    print("\n--- Scenario A: multi-search then correct close-out ---")
    service = make_service()
    verdict, note = "PASS", ""
    try:
        result = service.chat("帮我配一套客厅，预算有限")
        events = service.claude.events
        print_call_sequence(events)

        searches = _search_calls(events)
        emitted = _emitted_naturally(events)
        forced = _forced_fallback_used(events)

        print(f"    -> search_furniture calls: {len(searches)}")
        for j, call in enumerate(searches, start=1):
            print(f"       search {j}: query={call.get('query')!r} "
                  f"category={call.get('category')!r} max_price={call.get('max_price')!r}")
        print(f"    -> emitted via emit_design_response naturally: {emitted}")
        print(f"    -> hit forced-tool_choice fallback (MAX_TOOL_ITERATIONS): {forced}")
        print(f"    -> used_fallback flag on response: {result.used_fallback}")

        if len(searches) >= 2 and emitted and not forced:
            verdict, note = "PASS", f"{len(searches)} searches, natural close-out"
        else:
            verdict = "FAIL"
            reasons = []
            if len(searches) < 2:
                reasons.append(f"only {len(searches)} search(es)")
            if forced:
                reasons.append("closed only under forced tool_choice")
            elif not emitted:
                reasons.append("never emitted")
            note = "; ".join(reasons) or "unexpected shape"
    except Exception as exc:
        traceback.print_exc()
        verdict, note = "CRASH", f"{type(exc).__name__}: {exc}"
    print(f"    ==> Scenario A: {verdict} ({note})")
    return {"verdict": verdict, "note": note}


def scenario_b(make_service) -> dict:
    """Multi-turn context: a follow-up that MODIFIES an earlier recommendation
    should NOT trigger a fresh search."""
    print("\n--- Scenario B: follow-up modification should not re-search ---")
    service = make_service()
    verdict, note = "PASS", ""
    try:
        print("  turn1: 推荐一个北欧风格的书柜")
        start = len(service.claude.events)
        service.chat("推荐一个北欧风格的书柜")
        turn1_events = service.claude.events[start:]
        print_call_sequence(turn1_events, indent="      ")
        print(f"    turn1 search_furniture calls: {len(_search_calls(turn1_events))}")

        print("  turn2: 刚才第一个换成深色的")
        start = len(service.claude.events)
        service.chat("刚才第一个换成深色的")
        turn2_events = service.claude.events[start:]
        print_call_sequence(turn2_events, indent="      ")
        turn2_searches = _search_calls(turn2_events)
        print(f"    turn2 search_furniture calls: {len(turn2_searches)}")

        if len(turn2_searches) == 0:
            verdict, note = "PASS", "turn2 did not re-search"
        else:
            verdict, note = "FAIL", f"turn2 wrongly searched {len(turn2_searches)}x"
    except Exception as exc:
        traceback.print_exc()
        dump_wire(service.messages)
        verdict, note = "CRASH", f"{type(exc).__name__}: {exc}"
    print(f"    ==> Scenario B: {verdict} ({note})")
    return {"verdict": verdict, "note": note}


def scenario_c(make_service) -> dict:
    """History compression under the Ollama (OpenAI) wire format. Runs enough
    turns to cross the compression threshold, then confirms compression fired,
    did not raise (splitting a tool_use/tool_result pair or an illegal message
    line would surface here), and that the conversation still continues."""
    print("\n--- Scenario C: history compression under Ollama wire format ---")
    service = make_service()
    turns = ["推荐一张沙发", "推荐一张茶几", "推荐一盏落地灯", "再推荐一块地毯"]
    verdict, note = "PASS", ""
    compressed = False
    try:
        for idx, message in enumerate(turns, start=1):
            before = len(service.messages)
            service.chat(message)
            after = len(service.messages)
            print(f"  turn{idx} {message!r}: messages {before} -> {after}"
                  f"{'  [COMPRESSED]' if after <= 2 < before else ''}")
            if after <= 2 < before:
                compressed = True
            # A successful post-compression turn is the continuation proof.
            if compressed and idx > 1:
                print(f"    continuation after compression OK (turn{idx} completed)")

        if not compressed:
            verdict, note = "FAIL", f"compression never triggered in {len(turns)} turns"
        else:
            verdict, note = "PASS", "compressed without error, conversation continued"
    except Exception as exc:
        traceback.print_exc()
        verdict = "CRASH"
        note = f"{type(exc).__name__}: {exc}"
        # Flag whether the crash is in our own code (integration bug) vs the model.
        tb_text = traceback.format_exc()
        if "conversation.py" in tb_text and "_compress" in tb_text:
            note += "  <-- inside _compress (candidate integration bug)"
        dump_wire(service.messages)
    print(f"    ==> Scenario C: {verdict} ({note})")
    return {"verdict": verdict, "note": note}


# --------------------------------------------------------------------------- #
# Driver
# --------------------------------------------------------------------------- #
def build_retriever():
    from backend.rag.retriever import FurnitureRetriever
    return FurnitureRetriever()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=MODELS)
    args = parser.parse_args()

    print("Building FurnitureRetriever (real retrieval, no mocks)...")
    try:
        retriever = build_retriever()
    except Exception as exc:
        print(f"FATAL: could not build retriever ({type(exc).__name__}: {exc}). "
              f"Scenario A needs real search — aborting.")
        traceback.print_exc()
        sys.exit(1)
    print("Retriever ready.\n")

    matrix: dict[str, dict[str, str]] = {}

    for model in args.models:
        print(f"\n{'=' * 74}\nMODEL: {model}  (LLM_BACKEND={os.environ['LLM_BACKEND']})\n{'=' * 74}")

        def make_service():
            client = RecordingClient(get_llm_client(model=model))
            return ConversationService(client, retriever=retriever, compression_threshold=COMPRESSION_THRESHOLD)

        results = {
            "A": scenario_a(make_service),
            "B": scenario_b(make_service),
            "C": scenario_c(make_service),
        }
        matrix[model] = {k: v["verdict"] for k, v in results.items()}
        matrix[model]["_notes"] = {k: v["note"] for k, v in results.items()}

    # ----------------------------------------------------------------------- #
    # Overview matrix
    # ----------------------------------------------------------------------- #
    print(f"\n\n{'=' * 74}\nOVERVIEW  (model x scenario)\n{'=' * 74}")
    header = f"{'model':<16} | {'A: multi-search':<16} | {'B: no re-search':<16} | {'C: compression':<16}"
    print(header)
    print("-" * len(header))
    for model in args.models:
        row = matrix.get(model, {})
        print(f"{model:<16} | {row.get('A', '-'):<16} | {row.get('B', '-'):<16} | {row.get('C', '-'):<16}")

    print("\nPer-cell notes:")
    for model in args.models:
        notes = matrix.get(model, {}).get("_notes", {})
        for scenario in ("A", "B", "C"):
            print(f"  {model} [{scenario}]: {notes.get(scenario, '-')}")

    print("\nReminder: separate (a) model-capability issues from (b) integration bugs.")
    print("A CRASH inside conversation.py (esp. _compress) is a (b) integration bug to fix;")
    print("a model that under-searches, hallucinates, or never emits is (a), recorded not fixed.")


if __name__ == "__main__":
    main()
