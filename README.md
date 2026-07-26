# RoomDesignAI

AI-powered interior design assistant. Describe your room, get furniture recommendations from a real IKEA product database, layout suggestions, and generated design previews — all through a conversational interface.


## Features

- **Conversational design** — Multi-turn chat with Claude, maintaining context across the session
- **Automatic history compression** — Long conversations are summarized and compressed automatically to stay within context limits
- **Style onboarding** — Choose from Scandinavian, Modern, Industrial, Japandi, Bohemian, or describe your own style
- **Multi-session support** — Multiple users with isolated conversation histories
- **RAG-powered recommendations**  — Semantic search over 2,900+ real IKEA products using sentence embeddings + ChromaDB
- **Image generation** *(in development)* — Pluggable backend: Claude text preview now, GPT Image 2 ready to swap in


## Getting Started

### Prerequisites
- Python 3.10
- Node.js 18+
- [uv](https://github.com/astral-sh/uv#installation)
- Anthropic API key

### Backend

```bash
# Install dependencies
uv sync

# Configure environment
cp .env.example .env
# Add your ANTHROPIC_API_KEY to .env

# Start the API server
uv run uvicorn main:app --reload
```

> **Note:** The RAG furniture search and image generation features are currently in development.
> The vector index (`.chroma/`) and image URL cache (`furniture_images.json`) are not included in this repository.
> To enable RAG locally, run the indexer once after setup:
> ```bash
> uv run python -m backend.rag.indexer   # ~2 min, requires internet
> ```

API available at `http://localhost:8000` — Swagger docs at `http://localhost:8000/docs`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`

### Start Both at Once (Windows)

```powershell
.\start.ps1
```



## RAG Evaluation

Retrieval quality is tracked with a 50-query hand-labeled eval set (`eval/queries.jsonl`, `eval/run_eval.py`). Two cheap, non-algorithmic fixes were applied on top of the dense-only baseline: enriching the embedded text with colour/material words recovered from the product link (`enriched-text`), and parsing an explicit price bound out of the query to filter on `price` metadata (`price-filter`).

| Version | Recall@5 | MRR@5 | latency mean |
|---|---|---|---|
| baseline | 0.400 | 0.310 | 13.6ms |
| enriched-text | 0.480 | 0.325 | — |
| price-filter | 0.560 | 0.463 | — |
| cheap-wins (both) | 0.640 | 0.531 | 15.6ms |
| hybrid (+ BM25/RRF) | 0.680 | 0.561 | 16.5ms |
| rerank (cross-encoder, disabled by default) | 0.640 | 0.463 | 114.2ms |

The two cheap-wins fixes are largely orthogonal: `price-filter` accounts for almost all of the gain on constrained ("under $X") queries, `enriched-text` accounts for the gain on direct queries. `hybrid` adds a BM25 sparse index fused with dense search via Reciprocal Rank Fusion (`retriever.py`, price filtering applied on both sides before fusion so constrained stays at 1.000). It lifts direct further (0.722 → 0.833, lexical overlap catches cases dense embeddings miss) but leaves vague/situational queries completely unmoved (0.188 → 0.188) — those queries don't share vocabulary with their correct answers at all, so neither dense nor sparse lexical matching can bridge the gap.

`rerank` tried closing that gap with a cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`) reordering each query's top-20 fused candidates. A feasibility check first confirmed the ceiling: vague Recall@20 is 0.375 vs Recall@5's 0.188, so about half of vague's correct answers are retrieved but ranked too low — real room for a reranker to help. In practice it partially delivered on that (vague 0.188 → 0.250), but at a net loss overall: **constrained dropped from 1.000 to 0.875** because the general-purpose, non-furniture-tuned cross-encoder ranked accessory/hardware items (e.g. a shelving-unit handle, a cross-brace) above the actual price-qualifying products it had no way to distinguish by price (price isn't in the embedded text), and direct also slipped (0.833 → 0.778). Latency went from ~16ms to ~114ms (~7x) for a net negative result. Given this, **reranking defaults to off** (`RAG_RERANK_ENABLED=1` to opt in) — the quality/speed tradeoff doesn't clear the bar as implemented, and closing the vague gap will need a domain-tuned reranker or query rewriting rather than this off-the-shelf one.

Full per-type breakdowns are in `eval/results/*.json`.


## Agent Evaluation

Retrieval quality is only half the agent. The other half is the tool-use loop itself: given a user turn, does the model decide to call `search_furniture` at the right moments, fill its arguments sensibly, and then close out through the `emit_design_response` tool? A 15-case conversation-level suite (`eval/agent_cases.jsonl`, `eval/run_agent_eval.py`) drives real `ConversationService.chat()` turns and scores that behavior. The harness is backend-agnostic (`LLM_BACKEND=ollama LLM_MODEL=<name>`), so the same cases can probe whether a local open model could stand in for Claude in the agent loop. Each case runs once — no retries-until-it-looks-good.

The suite scores two **orthogonal** axes separately, and keeping them apart is the whole point:

- **Decision & parameters** — `decision_accuracy` (call vs. don't-call matches expectation), `price_param_accuracy`, keyword and multi-call recall. *Did the model reason correctly about what to do?*
- **Structured output** — `emit_schema_ok_rate`: the fraction of cases where the model produced a schema-valid `emit_design_response` payload **on its own** (`used_fallback=False`), without the service's internal degrade path stepping in. *Could the model actually express that decision in the required shape?*

| Model | decision_acc | param_acc | emit_schema_ok_rate | latency mean |
|---|---|---|---|---|
| Claude (API) | ~1.00 \* | 1.0 | — (not measured) † | 23.1s |
| lfm2.5 (local) | 0.933 | 1.0 | **0.933** (14/15) | 45.0s |
| gemma4:e4b (local) | 0.933 | 1.0 | **0.133** (2/15) | 34.5s |

\* Adjusted: the pre-fix baseline recorded 0.933, but both scored failures were JSON-formatting crashes rather than decision errors (see below).
† Not measured: the metric postdates the pre-fix Claude baseline, and the tool-enforced re-run exhausted the API credit balance before completing.

The two local models are statistically indistinguishable on the decision axis — both land at 0.933 (a single genuine miss each: an abstract-style question that they over-eagerly searched) with perfect price-parameter accuracy — yet they are worlds apart on structured output: **lfm2.5 emits a valid payload 93% of the time, gemma4:e4b only 13%.** gemma4:e4b decides *what* to recommend as well as lfm2.5 does, but it almost never manages to say it in the required schema; it leans on the fallback path on 13 of 15 cases (a missing `description` field, `layout_suggestions` returned as a list instead of a string, and similar). This is the orthogonality made concrete: **a model can be a competent agent reasoner and a poor structured-output generator at the same time**, and a single "did it return a `DesignResponse`?" pass/fail would have hidden the entire difference — both models "succeed" under that lens because the service degrades gracefully rather than crashing.

Claude's row tells the same story from the other direction. Its recorded pre-fix baseline `decision_accuracy` was 0.867, but both "failures" were `JSONDecodeError`s from the older free-text-JSON path — one on a case where the decision was in fact correct — not decision errors at all; adjusted for that, genuine decision accuracy is ~1.00. `emit_schema_ok_rate` is unavailable for Claude: the pre-fix baseline predates the metric, and the re-run under the tool-enforced schema exhausted the API credit balance (11/15 `BadRequestError`), so it was not completed to avoid further cost. That formatting-vs-decision confound is exactly why the pipeline moved to a tool-enforced `emit_design_response` with an internal fallback, and why the eval reports `emit_schema_ok_rate` as its own column: formatting failures are decoupled from — and no longer masquerade as — decision failures.

One clear negative result: **latency is not a reason to go local.** Both local models are slower than the Claude API (34.5–45.0s vs. 23.1s, ~1.5–2x), even running on-device with no network round-trip. The realistic read is that lfm2.5 is the only local candidate that holds up across all three axes — decision, parameters, and self-produced structured output — and its cost is throughput, not quality; gemma4:e4b is disqualified by the structured-output axis alone despite reasoning just as well. (`n=15`, so a one-case swing is ±0.067; treat these as directional, not precise.) Per-case records for both runs are in `eval/results/agent-lfm2.5.json` and `eval/results/agent-gemma4-e4b.json`.