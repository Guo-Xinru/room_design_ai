# RoomDesignAI

AI-powered interior design assistant. Describe what you're looking for and get furniture recommendations from a real IKEA product catalog, layout suggestions, and a conversational, iterative refinement loop.

Unlike image-only redesign tools, RoomDesignAI combines conversational understanding, **hybrid RAG retrieval** over a real product catalog, and an **agentic tool-use loop** where the model decides when to search and how to respond. Both the retrieval layer and the agent behavior have their own **evaluation harnesses**, and the LLM backend is **swappable between the Claude API and local models** (via Ollama) at runtime — evaluated head-to-head.

## Features

- **Conversational design** — Multi-turn chat that maintains context across the session, with automatic history compression for long conversations.
- **Category-anchored onboarding** — Pick a furniture type (required), then optionally refine by colour, style, and budget. All preset values are drawn from the real catalog, so selections always map to available products.
- **Hybrid RAG retrieval** — Dense embeddings + BM25 fused via Reciprocal Rank Fusion, with price-metadata filtering. Evaluated on a hand-labeled query set (Recall@5 improved 0.40 → 0.68 across iterations).
- **Agentic tool use** — The model decides _when_ to search the catalog and closes out through a schema-enforced response tool, with a graceful fallback path when structured output fails.
- **Swappable LLM backend** — Run on the Claude API or on local open models via Ollama, selectable at runtime. The two are evaluated head-to-head on agent behavior.
- **Multi-session support** — Isolated conversation histories per session.
- **Image generation** _(optional, off by default)_ — Pluggable image backend behind a stub; can be enabled to swap in a real generator.

## Quick Start

RoomDesignAI runs on a **local model with no API key required** (recommended for trying it out), or on the Claude API. Choose one backend below.

### Prerequisites

- Python 3.10
- Node.js 18+
- [uv](https://github.com/astral-sh/uv#installation)
- One backend:
  - **Local (no API key):** [Ollama](https://ollama.com/) installed, with a model pulled — `ollama pull lfm2.5`
  - **Claude API (optional):** an Anthropic API key

### 1. Backend

```bash
# Install dependencies
uv sync

# Build the vector index (required — the .chroma/ index is gitignored)
# Requires the Kaggle IKEA product dataset available to the indexer.
uv run python -m backend.rag.indexer   # ~2 min, requires internet

# Configure environment
cp .env.example .env
```

Then pick a backend by setting environment variables in `.env`:

**Local (Ollama):**

```bash
LLM_BACKEND=ollama
LLM_MODEL=lfm2.5
# make sure `ollama serve` is running and the model is pulled
```

**Claude API:**

```bash
LLM_BACKEND=anthropic
ANTHROPIC_API_KEY=sk-...
```

Start the server:

```bash
uv run uvicorn main:app --reload
```

API available at `http://localhost:8000` — Swagger docs at `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

### Start both at once (Windows)

```powershell
.\start.ps1
```

> **Model selector:** The UI exposes a runtime model switch. Backends that aren't available (e.g. Claude with no configured key, or Ollama not running) appear disabled with a reason, rather than failing on send. Switching models starts a fresh conversation.

## Architecture

The system evolved from a fixed retrieval pipeline into an agentic loop:

- **v1 — Pipeline:** every user turn unconditionally built a query, retrieved, and passed results to the model.
- **v2 — Agent:** the model itself decides whether to call `search_furniture`, with what arguments, and how many times, then closes out through a schema-enforced `emit_design_response` tool. Retrieval quality plateaued around 0.68; the remaining bottleneck wasn't the retriever but _when_ and _what_ to retrieve — an orchestration problem — so retrieval was moved behind a tool the model controls.

```
User turn
   ↓
Model (with tools)  ←──────────────┐
   ↓                               │
 need to search? ── no ──┐         │
   ↓ yes                 │         │
 search_furniture        │         │  (loop, ≤ MAX_ITERATIONS)
 [dense ⊕ BM25, RRF,     │         │
  price filter]          │         │
   ↓                     │         │
 top-k products ─────────┴─────────┘
   ↓
 emit_design_response (schema-enforced)
   ↓
 Answer + recommendations
```

## RAG Evaluation

Retrieval quality is tracked with a 50-query hand-labeled eval set (`eval/queries.jsonl`, `eval/run_eval.py`). Queries span three types — direct ("a small white desk"), constrained ("an office chair under 100"), and vague/situational ("something to store books in a small bedroom") — and all `relevant_item_ids` were labeled by scanning product metadata directly, never by querying the retriever under test, to avoid circular evaluation.

Two cheap, non-algorithmic fixes were applied on top of the dense-only baseline: enriching the embedded text with colour/material words recovered from the product link slug (`enriched-text`), and parsing an explicit price bound out of the query to filter on `price` metadata (`price-filter`).

| Version                                     | Recall@5 | MRR@5 | latency mean |
| ------------------------------------------- | -------- | ----- | ------------ |
| baseline                                    | 0.400    | 0.310 | —            |
| enriched-text                               | 0.480    | 0.325 | —            |
| price-filter                                | 0.560    | 0.463 | —            |
| cheap-wins (both)                           | 0.640    | 0.531 | 15.6ms       |
| hybrid (+ BM25/RRF)                         | 0.680    | 0.561 | 16.5ms       |
| rerank (cross-encoder, disabled by default) | 0.640    | 0.463 | 114.2ms      |

The two cheap-wins fixes are largely **orthogonal**: `price-filter` accounts for almost all of the gain on constrained ("under $X") queries, `enriched-text` accounts for the gain on direct queries. They were run as separate labels precisely so each change's contribution could be attributed — an ablation in miniature. `hybrid` adds a BM25 sparse index fused with dense search via Reciprocal Rank Fusion (`retriever.py`; price filtering is applied on both sides before fusion so constrained stays at 1.000). It lifts direct further (0.722 → 0.833 — lexical overlap catches proper-noun product names like MALM/BILLY that dense embeddings miss) but leaves vague/situational queries completely unmoved (0.188 → 0.188): those queries share no vocabulary with their correct answers, so neither dense nor sparse lexical matching can bridge the "scenario → category" gap.

`rerank` tried closing that gap with a cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`) reordering each query's top-20 fused candidates. A feasibility check first established the ceiling: vague Recall@20 is 0.375 vs. Recall@5's 0.188, so about half of vague's correct answers are retrieved but ranked too low — genuine room for a reranker. In practice it partially delivered there (vague 0.188 → 0.250), but at a **net loss overall: constrained dropped from 1.000 to 0.875** because the general-purpose, non-furniture-tuned cross-encoder ranked accessory/hardware items (a shelving-unit handle, a cross-brace) above the actual price-qualifying products — it has no way to tell them apart on price, since price isn't in the embedded text. Direct also slipped (0.833 → 0.778), and latency went from ~16ms to ~114ms (~7x). Given the net-negative result, **reranking defaults to off** (`RAG_RERANK_ENABLED=1` to opt in). Closing the vague gap will need a domain-tuned reranker or query rewriting, not this off-the-shelf one.

**A note on measurement.** During an unrelated regression check, identical code produced slightly different Recall@5 across runs (~0.66–0.68), traced to tie-breaking among equal RRF scores at the top-5 boundary. On a 16-query segment, one flipped case is ≈ ±0.06 — comparable to some of the gains being measured. Single-run numbers here should be read as **directional, not precise**; the takeaway is that evaluations at this sample size need variance awareness, not just a point estimate. Full per-type breakdowns are in `eval/results/*.json`.

## Agent Evaluation

Retrieval quality is only half the agent. The other half is the tool-use loop itself: given a user turn, does the model decide to call `search_furniture` at the right moments, fill its arguments sensibly, and then close out through the `emit_design_response` tool? A 15-case conversation-level suite (`eval/agent_cases.jsonl`, `eval/run_agent_eval.py`) drives real `ConversationService.chat()` turns and scores that behavior. The harness is backend-agnostic (`LLM_BACKEND=ollama LLM_MODEL=<name>`), so the same cases can probe whether a local open model could stand in for Claude in the agent loop. Each case runs once — no retries-until-it-looks-good.

The suite scores two **orthogonal** axes separately, and keeping them apart is the whole point:

- **Decision & parameters** — `decision_accuracy` (call vs. don't-call matches expectation), `price_param_accuracy`, keyword and multi-call recall. _Did the model reason correctly about what to do?_
- **Structured output** — `emit_schema_ok_rate`: the fraction of cases where the model produced a schema-valid `emit_design_response` payload **on its own** (`used_fallback=False`), without the service's internal degrade path stepping in. _Could the model actually express that decision in the required shape?_

| Model              | decision_acc | param_acc | emit_schema_ok_rate | latency mean |
| ------------------ | ------------ | --------- | ------------------- | ------------ |
| Claude (API)       | ~1.00 \*     | 1.0       | — (not measured) †  | 23.1s        |
| lfm2.5 (local)     | 0.933        | 1.0       | **0.933** (14/15)   | 45.0s        |
| gemma4:e4b (local) | 0.933        | 1.0       | **0.133** (2/15)    | 34.5s        |

\* Adjusted: the pre-fix baseline recorded 0.867, but both scored failures were `JSONDecodeError`s from the older free-text-JSON path — one on a case whose decision was in fact correct — not decision errors. Adjusted for that confound, genuine decision accuracy is ~1.00.
† Not measured: the metric postdates the pre-fix Claude baseline, and the tool-enforced re-run exhausted the API credit balance (11/15 `BadRequestError`) before completing. It was left incomplete to avoid further cost.

The two local models are **statistically indistinguishable on the decision axis** — both land at 0.933 (a single genuine miss each: an abstract-style question they over-eagerly searched) with perfect price-parameter accuracy — yet they are **worlds apart on structured output: lfm2.5 emits a valid payload 93% of the time, gemma4:e4b only 13%.** gemma4:e4b decides _what_ to recommend as well as lfm2.5 does, but almost never manages to say it in the required schema; it leans on the fallback path in 13 of 15 cases (a missing `description` field, `layout_suggestions` returned as a list instead of a string, and similar).

This is the orthogonality made concrete: **a model can be a competent agent reasoner and a poor structured-output generator at the same time.** A single "did it return a `DesignResponse`?" pass/fail would have hidden the entire difference — both models "succeed" under that lens because the service degrades gracefully rather than crashing. That formatting-vs-decision confound is also why the pipeline moved to a tool-enforced `emit_design_response` with an internal fallback, and why the eval reports `emit_schema_ok_rate` as its own column.

One clear negative result: **latency is not a reason to go local.** Both local models are slower than the Claude API (34.5–45.0s vs. 23.1s, ~1.5–2x), even running on-device with no network round-trip. The realistic read is that lfm2.5 is the only local candidate that holds up across all three axes — decision, parameters, and self-produced structured output — and its cost is throughput, not quality; gemma4:e4b is disqualified by the structured-output axis alone despite reasoning just as well. (`n=15`, so a one-case swing is ±0.067; treat these as directional, not precise.) Per-case records are in `eval/results/agent-lfm2.5.json` and `eval/results/agent-gemma4-e4b.json`.

## Local Model Support

The agent was built and validated on Claude, then re-targeted to local models (via Ollama) to explore zero-cost, data-stays-local deployment — with Claude re-cast from production backend to evaluation baseline.

**Provider abstraction.** The LLM client sits behind a single interface (`get_llm_client()`, switched by `LLM_BACKEND` / `LLM_MODEL`), with Anthropic and Ollama implementations. Tool definitions have a single source of truth; each backend converts between Anthropic and OpenAI tool formats internally. Because the unified response shape mirrors Anthropic's block structure, the agent loop itself changed **zero lines** when adding the Ollama backend — the payoff of a clean abstraction boundary.

**Integration bugs the abstraction surfaced.** "Validated on Claude" did not mean "correct on Ollama." End-to-end testing under the Ollama wire format caught three integration bugs invisible on the Anthropic path: an assistant message with `content=None` (produced when a model turn is tool-call-only) crashed the compression logic and was rejected by the Ollama endpoint (fixed with one `text or ""`), and a malformed tool argument (`max_price="None"`) took down a whole turn until a coercion layer was added at every "trust-the-model-output" boundary. The recurring lesson: each point where the system trusts model output is a robustness risk that needs a boundary check.

**Screening four candidates.** Before formal scoring, four local models were probed end-to-end on three demanding multi-turn scenarios. This was a qualitative go/no-go filter, not metrics:

| Model        | Multi-search close-out | Follow-up (no re-search) | Compression |
| ------------ | ---------------------- | ------------------------ | ----------- |
| gemma4:e2b   | ✗                      | ✗                        | ✓           |
| gemma4:e4b   | ✗                      | ✓                        | ✓           |
| lfm2.5       | ✓ \*                   | ✗                        | ✓           |
| qwen3.5:0.8b | ✗                      | ✗                        | ✗ (crash)   |

No model passed all three, but the failures were what mattered:

- **Multi-search close-out** (open-ended "furnish my living room, limited budget" → search several categories, then close out). Only lfm2.5 flowed through — it fired three parallel searches and emitted, though its payload wasn't fully schema-valid (the `*`). gemma4:e2b never searched at all, looping on clarifying questions until the forced-tool-choice safety net; qwen4 searched but never closed out on its own.
- **Follow-up without re-searching** ("make the first one dark"). Only gemma4:e4b correctly answered from context without a new search. The others re-searched — but note this is a _soft_ miss: "make it dark" can legitimately require finding a dark variant, so the pass/fail line here is genuinely ambiguous, and it did not disqualify lfm2.5.
- **Compression / robustness.** qwen3.5 (<1B) was the only crash — and not a random one: it filled `max_price="None"` (a string), which is exactly the malformed-argument case that motivated the coercion layer (Bug 3 above). The screening didn't just rank models; it surfaced a real robustness gap.

Two models — gemma4:e4b and lfm2.5 — were the only ones worth formal scoring, which the [Agent Evaluation](#agent-evaluation) section covers.

**Three orthogonal capability axes.** With those two scored, the picture decomposes cleanly: deciding _whether_ to search — local models mostly keep up; filling arguments — acceptable; producing schema-valid structured output — **the real bottleneck.** lfm2.5 clears all three; gemma4:e4b reasons just as well but fails structured output (13% schema-valid vs. 93%). An initial end-to-end probe suggested "all local models fall back," but the focused agent suite **refuted** that: on well-scoped tasks lfm2.5 is schema-valid 93% of the time. The bottleneck isn't an innate inability to fill schemas — it's the combination of open-ended, ambiguous input _and_ structured output that breaks smaller models.

**lfm2.5 is the local default.** It is the only local candidate that holds up across screening and all three scored axes, so it ships as the default local model (`LLM_MODEL=lfm2.5`), with Claude available as an API backend when configured.

**Product decision driven by the eval.** That finding reshaped the UI. The original style-card onboarding steered users toward pure style descriptions ("I want a modern redesign") — exactly the ambiguous input that makes local models fall back. Onboarding was rebuilt around a **required furniture category** (a concrete retrieval anchor) plus optional colour/style/budget refinements, so the generated query lands in the model's stable zone. A held-out "control" confirms the fix: free-text style input still falls back, while category-anchored input does not. Product scoped to capability, informed by measurement.

## Approach

A few principles run through the whole project:

- **Evaluation first.** Each stage builds its eval set before changing code. Retrieval and agent behavior each have their own harness.
- **Attribution by ablation.** Changes are run as separate labels so each one's contribution is measurable — the git history reads as an ablation log, one change per branch with numbers attached.
- **Negative results kept, not polished.** Reranking's net loss, local models' 2× latency, and a refuted "all models fail" hypothesis are all reported as-is.
- **Defensive boundaries.** Every point that trusts model output has a check or a degrade path; the fallback designed for Claude's formatting failures also held up under unforeseen local-model failures.
- **Honest limits.** Sample size (n=15–50), measurement variance, and the incomplete Claude re-run are stated rather than hidden.

## Known Limitations

- **Eval sample size.** 50 retrieval queries / 15 agent cases; a one-case swing is ±0.06–0.07. Numbers are directional.
- **Label coverage.** A few retrieval labels are known to be too narrow (e.g. a "seats 6" dining query that omits equivalent table+chair sets), slightly understating recall.
- **Constrained-query framing.** The price test queries follow an explicit "under $X" pattern that the regex matches directly; softer phrasings ("budget friendly", "around 100") currently fall back to no filter.
- **Category is a soft hint, not a hard filter** on the agent side — the retriever has no category `where` clause, so the category argument only shapes the query text.
- **Local structured output** remains the main gap for local deployment; closing it needs a stronger or fine-tuned model, not more prompting.
