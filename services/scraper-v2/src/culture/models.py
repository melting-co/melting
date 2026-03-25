from typing import List

from pydantic import BaseModel


class CultureReviewResult(BaseModel):
    vibe_tags: List[str]
    summary: str
    pros: List[str]
    cons: List[str]
    confidence_score: float
    sources_used: List[str]
    source_urls: List[str] = []
