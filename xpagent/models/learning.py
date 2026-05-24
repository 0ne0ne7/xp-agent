from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class LearningCard(BaseModel):
    exp_id: str
    title: str
    hypothesis: str
    outcome: str  # "WON" | "LOST" | "INCONCLUSIVE"
    primary_metric_lift: Optional[float] = None
    key_learnings: list[str]
    tags: list[str]
    related_experiments: list[str] = []
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
