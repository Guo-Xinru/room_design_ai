from pydantic import BaseModel


class FurnitureItem(BaseModel):
    name: str
    description: str
    reason: str


class DesignResponse(BaseModel):
    furniture_recommendations: list[FurnitureItem]
    layout_suggestions: str
    image_prompt: str
    response_text: str
    image_result: str | None = None
