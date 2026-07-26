"""Single source of truth for user-selectable conversation models.

Everything about which models the demo exposes lives here: the ordered list the
GET /models endpoint renders, the id -> (backend, model) mapping that /chat uses
to route a request through get_llm_client, and each model's availability rule.
To add a model, or to restore Claude once API credit is topped up, edit ONLY
this file — the frontend renders whatever /models returns and hardcodes nothing.

Availability is intentionally NOT a single uniform check:

- Claude uses a toggle (the CLAUDE_AVAILABLE env var), NOT "is an API key set".
  A key can be present but out of credit, which would advertise the model as
  usable and then fail at send time with a credit-balance error — a bad demo
  experience. Flip CLAUDE_AVAILABLE=1 when credit is restored; nothing else
  changes. A toggle is cheap, so it is also safe to re-check per /chat request.

- Ollama uses a real reachability probe against the local server. This touches
  the network, so it runs ONCE per /models call (never per /chat request) and
  is bounded by a short timeout so a dead server can't stall page load.
"""

import os
import urllib.request

# Reachability probe target for the local Ollama server. Kept as the bare host
# root (Ollama answers 200 "Ollama is running" there) rather than the /v1
# OpenAI-compat path, since we only need to know the server is up.
OLLAMA_PROBE_URL = os.getenv("OLLAMA_PROBE_URL", "http://localhost:11434/")
OLLAMA_PROBE_TIMEOUT_S = 1.5

CLAUDE_UNAVAILABLE_REASON = "Reference baseline — no API credit currently"


def _claude_available() -> bool:
    return os.getenv("CLAUDE_AVAILABLE", "false").strip().lower() in {"1", "true", "yes", "on"}


def _ollama_available() -> bool:
    try:
        with urllib.request.urlopen(OLLAMA_PROBE_URL, timeout=OLLAMA_PROBE_TIMEOUT_S) as resp:
            return 200 <= resp.status < 500
    except Exception:
        return False


# The catalog. `backend`/`model` feed get_llm_client(backend=, model=).
# `availability`:
#   - "toggle": cheap config flag; enforced both at /models and per /chat.
#   - "probe":  network reachability; run only at /models, never per /chat.
_MODELS: list[dict] = [
    {
        "id": "claude",
        "label": "Claude (API)",
        "backend": "anthropic",
        "model": "claude-sonnet-4-6",
        "availability": "toggle",
        "available_fn": _claude_available,
        "reason": CLAUDE_UNAVAILABLE_REASON,
    },
    {
        "id": "lfm2.5",
        "label": "LFM 2.5 (local)",
        "backend": "ollama",
        "model": "lfm2.5",
        "availability": "probe",
        "available_fn": _ollama_available,
        "reason": "Local Ollama server not reachable",
    },
]

# Used only when a /chat request omits `model`, to preserve prior behavior.
DEFAULT_MODEL_ID = "lfm2.5"


def list_models() -> list[dict]:
    """Public payload for GET /models. Runs each model's availability check once
    (including the Ollama network probe) and always returns every model — an
    unavailable one is marked available=false with a reason, never dropped, so
    the frontend can render it greyed out rather than making it vanish."""
    out = []
    for m in _MODELS:
        available = m["available_fn"]()
        entry = {"id": m["id"], "label": m["label"], "backend": m["backend"], "available": available}
        if not available:
            entry["reason"] = m["reason"]
        out.append(entry)
    return out


def get_model_spec(model_id: str) -> dict | None:
    return next((m for m in _MODELS if m["id"] == model_id), None)


def chat_precheck_block(model_id: str) -> str | None:
    """Cheap, per-/chat availability gate. Returns a reason string if the model
    must be refused before any backend call, else None. Only toggle-based models
    (Claude) are checked here; probe-based models (Ollama) are deliberately NOT
    network-probed per request — a mid-session backend outage is surfaced by
    catching the connection error at call time instead."""
    spec = get_model_spec(model_id)
    if spec is None:
        return f"Unknown model '{model_id}'"
    if spec["availability"] == "toggle" and not spec["available_fn"]():
        return spec["reason"]
    return None
