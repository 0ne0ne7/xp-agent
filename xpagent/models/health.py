from __future__ import annotations
from enum import Enum
from typing import Optional
from pydantic import BaseModel


class GuardrailStatus(str, Enum):
    GREEN = "GREEN"
    AMBER = "AMBER"
    RED = "RED"


class SRMResult(BaseModel):
    status: str  # "OK" | "SRM_DETECTED"
    p_value: float
    control_n: int
    treatment_n: int
    expected_split: float


class NoveltyResult(BaseModel):
    detected: bool
    week1_lift: Optional[float] = None
    week2_lift: Optional[float] = None
    notes: Optional[str] = None


class StoppingDecision(BaseModel):
    recommended: bool
    reason: str
    alpha_spent: Optional[float] = None


class HealthReport(BaseModel):
    date: str
    overall_status: str  # "GREEN" | "AMBER" | "RED" | "PAUSED"
    srm: SRMResult
    guardrails: dict[str, GuardrailStatus]
    novelty_effect: NoveltyResult
    early_stop: StoppingDecision
    actions: list[str]
