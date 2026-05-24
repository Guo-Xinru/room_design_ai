import json
import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.chatcore.claude import Claude
from backend.chatcore.conversation import ConversationService
from backend.chatcore.schemas import DesignResponse
from backend.image_gen import get_image_generator

load_dotenv()

logger = logging.getLogger(__name__)

_claude = Claude(model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6"))
_sessions: dict[str, ConversationService] = {}
_image_generator = get_image_generator()

try:
    from backend.rag.retriever import FurnitureRetriever
    _retriever: FurnitureRetriever | None = FurnitureRetriever()
except Exception:
    logger.warning("RAG retriever unavailable — furniture context disabled")
    _retriever = None


def _build_rag_query(user_message: str, history: list) -> str:
    """Build a richer retrieval query by appending recent user messages as context."""
    parts = []
    for msg in history[-6:]:
        if msg["role"] != "user":
            continue
        content = msg["content"] if isinstance(msg["content"], str) else ""
        if content.startswith("["):  # skip synthetic image-generation markers
            continue
        # strip prepended furniture context block, keep only the original message
        if "User message: " in content:
            content = content.split("User message: ", 1)[-1]
        parts.append(content.strip())
    parts.append(user_message)
    return " ".join(parts[-3:])  # current + up to 2 prior user messages


def _get_session(session_id: str) -> ConversationService:
    if session_id not in _sessions:
        _sessions[session_id] = ConversationService(_claude)
    return _sessions[session_id]


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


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


@app.post("/chat", response_model=DesignResponse)
def chat(request: ChatRequest):
    service = _get_session(request.session_id)
    try:
        furniture_context = None
        if _retriever is not None:
            rag_query = _build_rag_query(request.message, service.messages)
            try:
                furniture_context = _retriever.search(rag_query)
            except Exception:
                logger.warning("RAG search failed", exc_info=True)

        response = service.chat(request.message, furniture_context=furniture_context)
        return response
    except json.JSONDecodeError:
        raise HTTPException(status_code=422, detail="Claude returned invalid JSON")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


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
        _get_session(session_id).add_image_result(furniture_name, image_prompt)
        return {"image_result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/chat/{session_id}")
def clear_session(session_id: str):
    if session_id in _sessions:
        _sessions[session_id].clear()
    return {"cleared": session_id}
