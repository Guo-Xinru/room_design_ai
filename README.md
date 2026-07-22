# RoomDesignAI

AI-powered interior design assistant. Describe your room, get furniture recommendations from a real IKEA product database, layout suggestions, and generated design previews — all through a conversational interface.


## Features

- **Conversational design** — Multi-turn chat with Claude, maintaining context across the session
- **Automatic history compression** — Long conversations are summarized and compressed automatically to stay within context limits
- **Style onboarding** — Choose from Scandinavian, Modern, Industrial, Japandi, Bohemian, or describe your own style
- **Multi-session support** — Multiple users with isolated conversation histories
- **RAG-powered recommendations**  — Semantic search over 2,900+ real IKEA products using sentence embeddings + ChromaDB
- **Image generation** *(in development)* — Pluggable backend: Claude text preview now, GPT Image 2 ready to swap in


## RAG Evaluation

Retrieval quality is tracked with a 50-query hand-labeled eval set (`eval/queries.jsonl`, `eval/run_eval.py`). Two cheap, non-algorithmic fixes were applied on top of the dense-only baseline: enriching the embedded text with colour/material words recovered from the product link (`enriched-text`), and parsing an explicit price bound out of the query to filter on `price` metadata (`price-filter`).

| Version | Recall@5 | MRR@5 |
|---|---|---|
| baseline | 0.400 | 0.310 |
| enriched-text | 0.480 | 0.325 |
| price-filter | 0.560 | 0.463 |
| cheap-wins (both) | 0.640 | 0.531 |

The two fixes are largely orthogonal: `price-filter` accounts for almost all of the gain on constrained ("under $X") queries, `enriched-text` accounts for the gain on direct queries. Neither one moves vague/situational queries much (0.125 → 0.188) — that gap is a real retrieval-algorithm limitation (mapping a scenario description to the right category), not a missing-field problem, and will need hybrid search or reranking to close.

Full per-type breakdowns are in `eval/results/*.json`.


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



