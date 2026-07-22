"""Evaluation harness for the FurnitureRetriever RAG pipeline.

Computes Recall@5 and MRR@5 (overall and per query type), plus retrieval
latency (mean / p50 / p95), against the hand-labeled query set in
queries.jsonl. Uses only FurnitureRetriever's existing public `.search()`
method — no retrieval code is modified.

Usage:
    uv run python -m eval.run_eval --label baseline
    uv run python -m eval.run_eval --label baseline --queries eval/queries_sample.jsonl
"""

import argparse
import json
import re
import statistics
import time
from pathlib import Path

from backend.rag.retriever import FurnitureRetriever

EVAL_DIR = Path(__file__).parent
QUERIES_PATH = EVAL_DIR / "queries.jsonl"
RESULTS_DIR = EVAL_DIR / "results"
TOP_K = 5


def load_queries(path: Path) -> list[dict]:
    queries = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                queries.append(json.loads(line))
    return queries


def extract_item_id(metadata: dict) -> str | None:
    """Recover the underlying item_id from a retrieved item's `link` field.

    FurnitureRetriever.search() returns metadata plus a relevance_score but
    not the chroma document id itself. The trailing digits of the product
    link (after normalizing away IKEA's inconsistent leading-zero / "s"
    prefix) uniquely match the indexed item_id for every product in the
    collection, so we recover it from there instead of touching retriever.py.
    """
    link = metadata.get("link", "")
    match = re.search(r"(\d+)/?$", link)
    if not match:
        return None
    return str(int(match.group(1)))


def evaluate_query(retriever: FurnitureRetriever, query: dict, top_k: int) -> dict:
    relevant = set(query["relevant_item_ids"])

    start = time.perf_counter()
    results = retriever.search(query["query"], n_results=top_k)
    latency_ms = (time.perf_counter() - start) * 1000

    retrieved_ids = [extract_item_id(r) for r in results]
    hit_rank = next((i + 1 for i, rid in enumerate(retrieved_ids) if rid in relevant), None)

    return {
        "qid": query["qid"],
        "type": query["type"],
        "recall_hit": hit_rank is not None,
        "reciprocal_rank": (1.0 / hit_rank) if hit_rank else 0.0,
        "latency_ms": latency_ms,
        "retrieved_ids": retrieved_ids,
    }


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, round(pct / 100 * (len(ordered) - 1)))
    return ordered[idx]


def summarize(records: list[dict]) -> dict:
    n = len(records)
    if n == 0:
        return {"n": 0, "recall_at_5": 0.0, "mrr_at_5": 0.0,
                "latency_ms_mean": 0.0, "latency_ms_p50": 0.0, "latency_ms_p95": 0.0}
    latencies = [r["latency_ms"] for r in records]
    return {
        "n": n,
        "recall_at_5": round(sum(r["recall_hit"] for r in records) / n, 4),
        "mrr_at_5": round(sum(r["reciprocal_rank"] for r in records) / n, 4),
        "latency_ms_mean": round(statistics.mean(latencies), 2),
        "latency_ms_p50": round(percentile(latencies, 50), 2),
        "latency_ms_p95": round(percentile(latencies, 95), 2),
    }


def format_markdown_table(overall: dict, by_type: dict[str, dict]) -> str:
    lines = [
        "| Segment | N | Recall@5 | MRR@5 | Latency mean (ms) | p50 (ms) | p95 (ms) |",
        "|---|---|---|---|---|---|---|",
    ]
    row = lambda name, s: (
        f"| {name} | {s['n']} | {s['recall_at_5']:.3f} | {s['mrr_at_5']:.3f} | "
        f"{s['latency_ms_mean']:.1f} | {s['latency_ms_p50']:.1f} | {s['latency_ms_p95']:.1f} |"
    )
    lines.append(row("overall", overall))
    for qtype in sorted(by_type):
        lines.append(row(qtype, by_type[qtype]))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Evaluate the FurnitureRetriever RAG pipeline")
    parser.add_argument("--label", default="baseline", help="Name to save this run's results under")
    parser.add_argument("--queries", default=str(QUERIES_PATH), help="Path to a queries.jsonl file")
    parser.add_argument("--top-k", type=int, default=TOP_K, help="Cutoff for Recall@k / MRR@k")
    args = parser.parse_args()

    queries = load_queries(Path(args.queries))
    retriever = FurnitureRetriever()
    retriever.search("warmup query to trigger lazy model/index loading", n_results=args.top_k)
    records = [evaluate_query(retriever, q, top_k=args.top_k) for q in queries]

    overall = summarize(records)
    by_type: dict[str, list[dict]] = {}
    for r in records:
        by_type.setdefault(r["type"], []).append(r)
    by_type_summary = {qtype: summarize(rs) for qtype, rs in by_type.items()}

    print(format_markdown_table(overall, by_type_summary))

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RESULTS_DIR / f"{args.label}.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({
            "label": args.label,
            "top_k": args.top_k,
            "overall": overall,
            "by_type": by_type_summary,
            "per_query": records,
        }, f, indent=2)
    print(f"\nSaved results to {output_path}")


if __name__ == "__main__":
    main()
