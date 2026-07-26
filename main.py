import json
import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.chatcore.conversation import ConversationService
from backend.chatcore.llm_client import get_llm_client
from backend.chatcore.schemas import DesignResponse
from backend.image_gen import get_image_generator

load_dotenv()

logger = logging.getLogger(__name__)

# LLM_BACKEND defaults to "anthropic" (see get_llm_client), so existing
# behavior is unchanged unless LLM_BACKEND=ollama is set. CLAUDE_MODEL is kept
# as a backend-specific override for compatibility with existing configs;
# LLM_MODEL works for either backend.
_claude = get_llm_client(model=os.getenv("CLAUDE_MODEL"))
_sessions: dict[str, ConversationService] = {}
_image_generator = get_image_generator()

try:
    from backend.rag.retriever import FurnitureRetriever
    _retriever: FurnitureRetriever | None = FurnitureRetriever()
except Exception:
    logger.warning("RAG retriever unavailable — furniture context disabled")
    _retriever = None


def _get_session(session_id: str) -> ConversationService:
    if session_id not in _sessions:
        _sessions[session_id] = ConversationService(_claude, retriever=_retriever)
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
        return service.chat(request.message)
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
