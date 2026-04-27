# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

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

Phase 1: Core conversation only (no RAG, no image gen yet)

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

Support both full history and summary compression (configurable)

## Key Decisions

- Image generation only triggered by user confirmation
- No LangChain/LlamaIndex - use Anthropic SDK directly
