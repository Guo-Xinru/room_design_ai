import json
import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.chatcore.claude import Claude
from backend.chatcore.conversation import ConversationService
from backend.chatcore.schemas import DesignResponse
from backend.image_gen import get_image_generator
from backend.rag import FurnitureRetriever

load_dotenv()

_claude = Claude(model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6"))
_sessions: dict[str, ConversationService] = {}
_retriever = FurnitureRetriever()
_image_generator = get_image_generator()


def _get_session(session_id: str) -> ConversationService:
    if session_id not in _sessions:
        _sessions[session_id] = ConversationService(_claude)
    return _sessions[session_id]


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    generate_image: bool = False


app = FastAPI(title="Room Design AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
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
        furniture_context = _retriever.search(request.message)
        response = service.chat(request.message, furniture_context=furniture_context)
        if request.generate_image and response.image_prompt:
            response.image_result = _image_generator.generate(response.image_prompt)
        return response
    except json.JSONDecodeError:
        raise HTTPException(status_code=422, detail="Claude returned invalid JSON")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/chat/{session_id}")
def clear_session(session_id: str):
    if session_id in _sessions:
        _sessions[session_id].clear()
    return {"cleared": session_id}
