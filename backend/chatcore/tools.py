"""Tool definitions exposed to Claude for the design conversation.

Keeping the schema and the search-text construction here (rather than in
conversation.py) means the retrieval-triggering logic can be reasoned about
and tested on its own.
"""

SEARCH_FURNITURE_TOOL = {
    "name": "search_furniture",
    "description": (
        "Search the IKEA furniture database for products matching a description. "
        "Call this when the user is looking for, asking about, or wants a recommendation "
        "for a specific piece of furniture or storage/seating/lighting item — e.g. "
        "'a bookcase for a small bedroom', 'a dining table for 6', 'an affordable office chair'. "
        "For a request that implies several distinct pieces (e.g. 'furnish my living room', "
        "'I need a bed and a wardrobe'), call this tool once per piece needed (once for a sofa, "
        "once for a coffee table, etc.) rather than one combined query.\n\n"
        "Do NOT call this when the user is discussing a piece already recommended earlier in "
        "the conversation (asking about its color, placement, price, or fit), making small talk, "
        "or asking about a general design concept or style rather than a specific item to find.\n\n"
        "query: retrieval-friendly product-catalog vocabulary, NOT a copy of the user's raw "
        "sentence. Translate the need into the kind of noun phrase that would appear in a "
        "product listing — e.g. user says 'something to store books in a small bedroom' -> "
        "query 'bookcase shelf storage unit'.\n\n"
        "max_price: interpret semantic budget language, not just explicit numbers — 'budget "
        "friendly' / 'not too expensive' / 'cheap' should still resolve to a reasonable numeric "
        "ceiling for the kind of item requested, 'around 100' -> 100, explicit 'under $80' -> 80. "
        "Leave it null only when the user gave no budget signal at all."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Retrieval-friendly furniture description, in product-catalog vocabulary.",
            },
            "max_price": {
                "type": ["number", "null"],
                "description": "Upper price bound in USD inferred from the user's budget language, or null if none was given.",
            },
            "category": {
                "type": ["string", "null"],
                "description": "Optional furniture category hint, e.g. 'Chairs', 'Tables & desks'. Null if not applicable.",
            },
        },
        "required": ["query", "max_price", "category"],
    },
}


EMIT_DESIGN_RESPONSE_TOOL_NAME = "emit_design_response"

# Mirrors backend.chatcore.schemas.DesignResponse: furniture_recommendations,
# layout_suggestions, image_prompt, response_text. image_result and tool_calls
# are excluded on purpose — those are filled in by the app (image generation
# endpoint, tool-call bookkeeping) rather than by the model.
EMIT_DESIGN_RESPONSE_TOOL = {
    "name": EMIT_DESIGN_RESPONSE_TOOL_NAME,
    "description": (
        "Deliver your finished design response to the user. This is the ONLY way to return a "
        "result — never write your final answer as plain text or as JSON in a text block; "
        "always call this tool instead. Call it exactly once, as your last action for the turn, "
        "once you have everything you need (including search_furniture results, if you searched). "
        "Ground furniture_recommendations in the actual products a search returned rather than "
        "inventing items, whenever you called search_furniture."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "furniture_recommendations": {
                "type": "array",
                "description": "Suggested furniture pieces, grounded in search_furniture results when you called it.",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Product name."},
                        "description": {"type": "string", "description": "What it is (size, material, price, etc.)."},
                        "reason": {"type": "string", "description": "Why this piece fits the user's request."},
                    },
                    "required": ["name", "description", "reason"],
                },
            },
            "layout_suggestions": {
                "type": "string",
                "description": "Spatial arrangement and flow advice for the room.",
            },
            "image_prompt": {
                "type": "string",
                "description": "Vivid English prompt for image generation, describing the final room scene.",
            },
            "response_text": {
                "type": "string",
                "description": "Friendly natural language reply to show the user.",
            },
        },
        "required": ["furniture_recommendations", "layout_suggestions", "image_prompt", "response_text"],
    },
}


def build_search_text(query: str, max_price: float | None, category: str | None) -> str:
    """Turn the tool's structured arguments into the query text retriever.py expects.

    retriever.py is not modified by this change — it still only accepts a
    single free-text query and recovers a price bound from phrases like
    "under 100" via regex. Claude has already done the actual semantic work
    of turning budget language ("budget friendly", "around 100") into a
    concrete number via `max_price`, so we deterministically render that
    number as "under {max_price}" here rather than trusting the LLM's own
    phrasing to happen to match the regex. `category`, by contrast, has no
    corresponding hard filter in retriever.py — it's folded into the query
    text as a soft lexical/semantic nudge only, since category is already
    part of the indexed chunk text.
    """
    parts = [query]
    if category:
        parts.append(category)
    if max_price is not None:
        parts.append(f"under {max_price}")
    return " ".join(parts)
