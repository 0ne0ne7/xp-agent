from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class ValidationResult(BaseModel):
    is_valid: bool
    smart_scores: dict[str, bool]
    gaps: list[str]
    suggestion: Optional[str] = None


class MetricSuggestion(BaseModel):
    primary_metric: str
    guardrail_metrics: list[str]
    rationale: str


class ExperimentBrief(BaseModel):
    exp_id: str
    hypothesis: str
    primary_metric: str
    guardrail_metrics: list[str]
    mde: float
    sample_size_per_variant: int
    estimated_runtime_days: int
    traffic_split: str = "50/50"
    risks: list[str] = Field(default_factory=list)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
