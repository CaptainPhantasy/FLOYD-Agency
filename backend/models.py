"""Pydantic schemas for the Semantic Extraction API."""

from pydantic import BaseModel, Field


class PromptInput(BaseModel):
    raw_text: str = Field(..., min_length=10, description="The raw prompt text to analyze")


class GateResult(BaseModel):
    gate: str
    found: bool
    value: str
    confidence: float = Field(0.0, ge=0.0, le=1.0, description="Cosine similarity score")


class AnalysisResponse(BaseModel):
    results: list[GateResult]
    tier: str = "3"
    model_used: str = "all-MiniLM-L6-v2"
