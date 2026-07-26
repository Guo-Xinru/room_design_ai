# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Language

- Conversation: Chinese (中文)
- Code, comments, variable names, commits: English

## Package Manager

This project uses `uv`. Always use `uv` commands, never `pip` directly.

```bash
uv sync                    # install dependencies
uv add <package>           # add a dependency
uv add --dev <package>     # add a dev dependency
uv run <command>           # run a command in the venv
```

## Common Commands

```bash
# Run the app
uv run uvicorn main:app --reload

# Run tests
uv run pytest
uv run pytest tests/test_foo.py::test_bar   # single test

# Lint / format
uv run ruff check .
uv run ruff format .
```

## Environment

Copy `.env` and populate API keys before running:

- `ANTHROPIC_API_KEY` — Claude API (Anthropic SDK)
- `OPENAI_API_KEY` — OpenAI API

Python version is pinned to 3.10 via `.python-version`.

## Architecture

This is a **FastAPI** web service for AI-powered room design. Intended stack:

- **FastAPI + Uvicorn** — HTTP API server (`main.py` exposes the `app` object)
- **Anthropic SDK** (`anthropic`) — Claude models for design reasoning/generation
- **OpenAI SDK** (`openai`) — optional secondary model provider
- **Pillow** — image processing for room photos and generated designs
- **python-multipart** — multipart form uploads (room images from clients)
- **python-dotenv** — loads `.env` at startup

The expected flow: client uploads a room image → API processes it with Pillow → sends to Claude/OpenAI with a design prompt → returns generated design suggestions or images.

## Project Context

AI-powered interior design assistant with conversational memory,
RAG-based furniture recommendations, and image generation.

## Current Phase

Phase 1 complete. Phase 2 (image generation) is next.

### Progress

| Module                                             | File                               | Status            |
| -------------------------------------------------- | ---------------------------------- | ----------------- |
| Claude client wrapper                              | `backend/chatcore/claude.py`       | Done              |
| Pydantic schemas                                   | `backend/chatcore/schemas.py`      | Done              |
| Multi-turn conversation + auto history compression | `backend/chatcore/conversation.py` | Done              |
| FastAPI app + multi-session management             | `main.py`                          | Done              |
| Image generation                                   | `backend/image_gen.py`             | Pending (Phase 2) |
| Frontend                                           | `frontend/`                        | Pending           |

### API Endpoints

| Method   | Path                 | Description                              |
| -------- | -------------------- | ---------------------------------------- |
| `GET`    | `/health`            | Liveness check                           |
| `POST`   | `/chat`              | Send a message, returns `DesignResponse` |
| `DELETE` | `/chat/{session_id}` | Clear conversation history for a session |

#### POST /chat request body

```json
{
  "message": "I have a 10m² bedroom, modern minimalist style",
  "session_id": "user-alice"
}
```

#### POST /chat response shape

```json
{
  "furniture_recommendations": [
    { "name": "...", "description": "...", "reason": "..." }
  ],
  "layout_suggestions": "...",
  "image_prompt": "...",
  "response_text": "..."
}
```

## Tech Stack

- Backend: FastAPI + Python (uv)
- Frontend: Next.js + TypeScript + Tailwind (later)
- AI: Claude API (conversation) + GPT Image 2 (image gen, later)
- Package manager: uv

## Claude Output Format

Claude must return structured JSON with:

- furniture_recommendations: list of furniture items
- layout_suggestions: room layout logic
- image_prompt: prompt for GPT Image 2
- response_text: natural language reply to user

## Conversation History Strategy

Auto compression: when `len(messages) >= compression_threshold` (default 10, ~5 turns), the full history is summarized by Claude and replaced with a 2-message context. Threshold is configurable via `ConversationService(claude, compression_threshold=N)`.

Session management: in-memory `dict[str, ConversationService]` keyed by `session_id`. Resets on server restart (Redis for persistence later).

## Key Decisions

- Image generation only triggered by user confirmation
- No LangChain/LlamaIndex - use Anthropic SDK directly
