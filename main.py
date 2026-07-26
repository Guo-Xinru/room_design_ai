import json
import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from openai import APIConnectionError
from pydantic import BaseModel

from backend.chatcore import model_catalog
from backend.chatcore.conversation import ConversationService
from backend.chatcore.llm_client import get_llm_client
from backend.chatcore.schemas import DesignResponse
from backend.chatcore.text_cleanup import clean_response_text
from backend.image_gen import get_image_generator

load_dotenv()

logger = logging.getLogger(__name__)

_image_generator = get_image_generator()

# Each session is pinned to the model it was created with. Switching models is
# treated as a new conversation (see _get_session): Anthropic and Ollama use
# different message-line wire formats (tool_use/tool_result vs tool_calls/
# role="tool"), so carrying history across a switch would produce invalid
# histories — the discard is deliberate, not a shortcut.
_sessions: dict[str, ConversationService] = {}
_session_model: dict[str, str | None] = {}

try:
    from backend.rag.retriever import FurnitureRetriever
    _retriever: FurnitureRetriever | None = FurnitureRetriever()
except Exception:
    logger.warning("RAG retriever unavailable — furniture context disabled")
    _retriever = None


def _build_client(model_id: str | None):
    """Construct an LLM client for a catalog model id. `None` preserves the
    prior env-driven default (CLAUDE_MODEL / LLM_BACKEND), so a /chat request
    that omits `model` behaves exactly as before this change."""
    if model_id is None:
        return get_llm_client(model=os.getenv("CLAUDE_MODEL"))
    spec = model_catalog.get_model_spec(model_id)
    return get_llm_client(model=spec["model"], backend=spec["backend"])


def _get_session(session_id: str, model_id: str | None) -> tuple[ConversationService, bool]:
    """Return the session for (session_id, model_id), plus whether a model
    switch just reset it. If the session exists under a different model, its
    history is discarded and a fresh conversation is started under the new
    model — no cross-backend history conversion is attempted."""
    switched = False
    if session_id in _sessions and _session_model.get(session_id) != model_id:
        del _sessions[session_id]
        switched = True
    if session_id not in _sessions:
        _sessions[session_id] = ConversationService(_build_client(model_id), retriever=_retriever)
        _session_model[session_id] = model_id
    return _sessions[session_id], switched


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    # Optional catalog model id (see GET /models). Omitted -> prior default
    # behavior, for backward compatibility with existing clients.
    model: str | None = None


app = FastAPI(title="Room Design AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/models")
def models():
    """Model list for the frontend selector. Availability is detected here once
    per call (including the Ollama reachability probe); every model is returned,
    unavailable ones flagged so the UI can grey them out rather than hide them."""
    return {"models": model_catalog.list_models()}


@app.post("/chat", response_model=DesignResponse)
def chat(request: ChatRequest):
    # Cheap availability gate for explicitly-selected models: refuse an
    # unavailable one (e.g. Claude with no credit) as a clean business error
    # WITHOUT calling the backend, so the demo never burns a failed API call.
    if request.model is not None:
        block_reason = model_catalog.chat_precheck_block(request.model)
        if block_reason is not None:
            raise HTTPException(
                status_code=409,
                detail=f"Model '{request.model}' is not available: {block_reason}",
            )

    service, switched = _get_session(request.session_id, request.model)
    try:
        result = service.chat(request.message)
    except json.JSONDecodeError:
        raise HTTPException(status_code=422, detail="Model returned invalid JSON")
    except APIConnectionError:
        # The selected backend (e.g. a local Ollama server that went down
        # mid-session) is unreachable — a clean 503, not a 500.
        raise HTTPException(
            status_code=503,
            detail="The selected model backend is currently unavailable. "
                   "Ensure the local Ollama server is running, or pick another model.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Display-layer cleanup of the bubble text only (never the structured
    # fields): normalize literal escape sequences a local model emitted as text.
    result.response_text = clean_response_text(result.response_text)
    result.model = request.model
    result.model_switched = switched
    return result


@app.post("/generate-image")
async def generate_image(
    furniture_name: str = Form(...),
    furniture_description: str = Form(...),
    image_prompt: str = Form(...),
    session_id: str = Form("default"),
    room_image: UploadFile | None = File(None),
):
    room_bytes = await room_image.read() if room_image else None
    prompt = (
        f"Place a {furniture_name} in this room. "
        f"Furniture details: {furniture_description}. "
        f"Room style: {image_prompt}"
    )
    try:
        result = _image_generator.generate(prompt, room_bytes)
        # Annotate the ongoing conversation if one exists; don't spin up (or
        # switch) a session just to record an image result.
        if session_id in _sessions:
            _sessions[session_id].add_image_result(furniture_name, image_prompt)
        return {"image_result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/chat/{session_id}")
def clear_session(session_id: str):
    if session_id in _sessions:
        _sessions[session_id].clear()
    return {"cleared": session_id}
