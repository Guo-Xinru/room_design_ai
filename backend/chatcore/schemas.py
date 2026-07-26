from pydantic import BaseModel


class FurnitureItem(BaseModel):
    name: str
    description: str
    reason: str


class ToolCallRecord(BaseModel):
    query: str
    max_price: float | None = None
    category: str | None = None
    result_count: int


class DesignResponse(BaseModel):
    furniture_recommendations: list[FurnitureItem]
    layout_suggestions: str
    image_prompt: str
    response_text: str
    image_result: str | None = None
    tool_calls: list[ToolCallRecord] = []
    used_fallback: bool = False
    # App-filled transport metadata (like image_result / tool_calls above): the
    # model id that actually answered this turn, and whether selecting a new
    # model discarded the prior session and started a fresh conversation. Not
    # produced by the model — set by the /chat handler.
    model: str | None = None
    model_switched: bool = False
