"""Conversation-level evaluation for the search_furniture tool-use loop.

Unlike eval/run_eval.py (which evaluates FurnitureRetriever.search() directly),
this drives real ConversationService.chat() calls through the configured LLM
backend (Anthropic by default, or a local Ollama model via LLM_BACKEND=ollama)
to check whether the model decides to call the tool at the right moments and
fills its arguments sensibly. On the Anthropic backend this costs real API
calls, so cases are replayed once per run — no retries-until-it-looks-good.

Usage:
    uv run python -m eval.run_agent_eval --label agent_baseline
    LLM_BACKEND=ollama LLM_MODEL=lfm2.5:latest \
        uv run python -m eval.run_agent_eval --label agent-lfm2.5
"""

import argparse
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from backend.chatcore.conversation import ConversationService
from backend.chatcore.llm_client import get_llm_client
from backend.rag.retriever import FurnitureRetriever

EVAL_DIR = Path(__file__).parent
CASES_PATH = EVAL_DIR / "agent_cases.jsonl"
RESULTS_DIR = EVAL_DIR / "results"

# Tolerance for max_price accuracy: absolute, since a flat percentage would be
# unreasonably tight for small values (e.g. a $100 chair) and unreasonably
# loose for large ones.
PRICE_TOLERANCE = 25.0


def load_cases(path: Path) -> list[dict]:
    cases = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def run_case(client, retriever, case: dict) -> dict:
    service = ConversationService(client, retriever=retriever)

    start = time.perf_counter()
    response = None
    error = None
    try:
        for message in case["messages"]:
            response = service.chat(message)
    except Exception as exc:  # noqa: BLE001 - defensive net; ConversationService itself should not raise anymore
        error = f"{type(exc).__name__}: {exc}"
    latency_s = time.perf_counter() - start

    # tool_calls (and, when a response exists, used_fallback) are read straight
    # off the DesignResponse regardless of `error`, so a schema/decision
    # failure is never confused with a tool-call-decision failure: with the
    # tool-enforced emit_design_response path, chat() should always return a
    # DesignResponse (falling back internally, flagged via used_fallback)
    # rather than raising — `error` here is only for genuinely unexpected
    # exceptions (e.g. network failures), not JSON/schema issues.
    tool_calls = response.tool_calls if response is not None else []
    used_fallback = response.used_fallback if response is not None else None
    queries_combined = " ".join(c.query for c in tool_calls).lower()

    if error is not None:
        return {
            "cid": case["cid"],
            "note": case["note"],
            "error": error,
            "used_fallback": used_fallback,
            "expect_tool_call": case["expect_tool_call"],
            "actual_tool_call": len(tool_calls) > 0,
            "decision_correct": False,
            "expect_min_calls": case["expect_min_calls"],
            "actual_calls": len(tool_calls),
            "min_calls_met": False,
            "expect_query_contains": case["expect_query_contains"],
            "keyword_hit": False,
            "expect_max_price": case["expect_max_price"],
            "expect_max_price_not_null": case["expect_max_price_not_null"],
            "actual_max_prices": [c.max_price for c in tool_calls if c.max_price is not None],
            "price_ok": False,
            "queries": [c.query for c in tool_calls],
            "latency_s": round(latency_s, 2),
            "api_call_count": service.api_call_count,
        }

    actual_tool_call = len(tool_calls) > 0
    decision_correct = actual_tool_call == case["expect_tool_call"]

    min_calls_met = (not case["expect_tool_call"]) or len(tool_calls) >= case["expect_min_calls"]

    keyword_hit = (
        not case["expect_query_contains"]
        or any(kw.lower() in queries_combined for kw in case["expect_query_contains"])
    )

    price_prices = [c.max_price for c in tool_calls if c.max_price is not None]
    if case["expect_max_price"] is not None:
        price_ok = any(abs(p - case["expect_max_price"]) <= PRICE_TOLERANCE for p in price_prices)
    elif case["expect_max_price_not_null"]:
        price_ok = len(price_prices) > 0
    else:
        price_ok = True  # no price expectation for this case

    return {
        "cid": case["cid"],
        "note": case["note"],
        "error": None,
        "used_fallback": used_fallback,
        "expect_tool_call": case["expect_tool_call"],
        "actual_tool_call": actual_tool_call,
        "decision_correct": decision_correct,
        "expect_min_calls": case["expect_min_calls"],
        "actual_calls": len(tool_calls),
        "min_calls_met": min_calls_met,
        "expect_query_contains": case["expect_query_contains"],
        "keyword_hit": keyword_hit,
        "expect_max_price": case["expect_max_price"],
        "expect_max_price_not_null": case["expect_max_price_not_null"],
        "actual_max_prices": price_prices,
        "price_ok": price_ok,
        "queries": [c.query for c in tool_calls],
        "latency_s": round(latency_s, 2),
        "api_call_count": service.api_call_count,
    }


def summarize(records: list[dict]) -> dict:
    n = len(records)
    decision_acc = sum(r["decision_correct"] for r in records) / n

    should_call = [r for r in records if r["expect_tool_call"]]
    min_calls_acc = sum(r["min_calls_met"] for r in should_call) / len(should_call) if should_call else None
    keyword_acc = sum(r["keyword_hit"] for r in should_call) / len(should_call) if should_call else None

    price_cases = [r for r in records if r["expect_max_price"] is not None or r["expect_max_price_not_null"]]
    price_acc = sum(r["price_ok"] for r in price_cases) / len(price_cases) if price_cases else None

    multi_call_cases = [r for r in records if r["expect_min_calls"] >= 2]
    multi_call_acc = (
        sum(r["min_calls_met"] for r in multi_call_cases) / len(multi_call_cases) if multi_call_cases else None
    )

    latencies = [r["latency_s"] for r in records]
    api_calls = [r["api_call_count"] for r in records]

    # Kept separate from decision_accuracy on purpose: a schema_failure (an
    # unexpected exception) or a fallback (DesignResponse.used_fallback) is a
    # final-answer-formatting problem, not evidence the tool-call decision
    # itself was wrong — conflating the two was exactly what made the earlier
    # (pre-tool-enforced) run's numbers hard to interpret.
    schema_failures = sum(1 for r in records if r["error"] is not None)
    fallback_count = sum(1 for r in records if r["used_fallback"] is True)

    # Core metric for the local-model experiment: how often the model produced
    # a schema-valid emit_design_response payload ON ITS OWN (used_fallback is
    # False), i.e. WITHOUT the internal degrade path kicking in. Deliberately a
    # separate rate from decision_accuracy / "didn't crash": a run can return a
    # DesignResponse every time yet reach it via fallback each time. Denominator
    # is all n cases, so an errored case (used_fallback None) counts as not-ok.
    # This is a read-only aggregate of the existing per-record used_fallback
    # flag — no scoring logic or case data is changed.
    emit_schema_ok = sum(1 for r in records if r["used_fallback"] is False)
    emit_schema_ok_rate = emit_schema_ok / n

    return {
        "n": n,
        "decision_accuracy": round(decision_acc, 4),
        "emit_schema_ok_rate": round(emit_schema_ok_rate, 4),
        "min_calls_accuracy": round(min_calls_acc, 4) if min_calls_acc is not None else None,
        "keyword_accuracy": round(keyword_acc, 4) if keyword_acc is not None else None,
        "price_param_accuracy": round(price_acc, 4) if price_acc is not None else None,
        "multi_call_recall": round(multi_call_acc, 4) if multi_call_acc is not None else None,
        "schema_failures": schema_failures,
        "fallback_count": fallback_count,
        "emit_schema_ok": emit_schema_ok,
        "latency_s_mean": round(sum(latencies) / n, 2),
        "api_calls_mean": round(sum(api_calls) / n, 2),
    }


def format_markdown_table(records: list[dict], summary: dict) -> str:
    lines = [
        "| cid | expect call | got call | min calls (exp/actual) | keyword hit | price ok | fallback | error | latency (s) | API calls |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in records:
        lines.append(
            f"| {r['cid']} | {r['expect_tool_call']} | {r['actual_tool_call']} "
            f"| {r['expect_min_calls']}/{r['actual_calls']} | {r['keyword_hit']} | {r['price_ok']} "
            f"| {r['used_fallback']} | {r['error'] or ''} "
            f"| {r['latency_s']} | {r['api_call_count']} |"
        )
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---|")
    for key, value in summary.items():
        lines.append(f"| {key} | {value} |")
    return "\n".join(lines)


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Evaluate the search_furniture tool-use loop")
    parser.add_argument("--label", default="agent_baseline", help="Name to save this run's results under")
    parser.add_argument("--cases", default=str(CASES_PATH), help="Path to an agent_cases.jsonl file")
    args = parser.parse_args()

    cases = load_cases(Path(args.cases))

    # Backend-agnostic: LLM_BACKEND selects the provider (anthropic by default,
    # or ollama for local models), LLM_MODEL picks the model. Routing through
    # the factory (instead of the previously hardcoded Claude) is what lets the
    # same eval, scoring untouched, run against local Ollama models.
    client = get_llm_client(model=os.getenv("LLM_MODEL"))
    retriever = FurnitureRetriever()

    records = []
    for case in cases:
        record = run_case(client, retriever, case)
        status = record.get("error") or ("OK" if record["decision_correct"] else "MISMATCH")
        print(f"  {record['cid']}: {status}")
        records.append(record)
    summary = summarize(records)

    print(format_markdown_table(records, summary))

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RESULTS_DIR / f"{args.label}.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({"label": args.label, "summary": summary, "cases": records}, f, indent=2, ensure_ascii=False)
    print(f"\nSaved results to {output_path}")


if __name__ == "__main__":
    main()
