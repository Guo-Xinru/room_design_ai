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


## Roadmap

- [x] Multi-turn conversation with history compression
- [x] Next.js frontend with chat + image panel
- [x] RAG pipeline (ChromaDB index + semantic retrieval)
- [x] Pluggable image generation backend
- [ ] Ship RAG + image generation end-to-end
- [ ] GPT Image 2 integration
- [ ] Redis session persistence
- [ ] RAG product filtering by price / category
- [ ] Mobile layout

