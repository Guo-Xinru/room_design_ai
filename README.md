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