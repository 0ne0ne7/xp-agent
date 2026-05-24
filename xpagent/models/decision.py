from __future__ import annotations
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class Recommendation(str, Enum):
    SHIP = "SHIP"
    DO_NOT_SHIP = "DO_NOT_SHIP"
    EXTEND = "EXTEND"


class BusinessImpact(BaseModel):
    annual_uplift_gbp: float
    monthly_uplift_gbp: float
    affected_users_annual: int


class BreachAssessment(BaseModel):
    any_breach: bool
    breached_metrics: list[str]
    severity: str  # "NONE" | "MINOR" | "MAJOR"


class SensitivityResult(BaseModel):
    base_annual_uplift_gbp: float
    at_20pct_decay_gbp: float
    at_50pct_decay_gbp: float
    break_even_decay_pct: float


class DecisionReport(BaseModel):
    exp_id: str
    recommendation: Recommendation
    confidence: str  # "high" | "medium" | "low"
    reasoning: str
    estimated_annual_impact_gbp: Optional[float] = None
    caveats: list[str] = Field(default_factory=list)
    alternative: Optional[str] = None
