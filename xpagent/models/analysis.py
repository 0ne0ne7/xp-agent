from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class FrequentistResult(BaseModel):
    p_value: float
    statistic: float
    ci_low: float
    ci_high: float
    relative_lift: float
    significant: bool


class BayesianResult(BaseModel):
    prob_treatment_better: float
    expected_loss: float
    credible_interval_low: float
    credible_interval_high: float


class SegmentResult(BaseModel):
    dimension: str
    value: str
    relative_lift: float
    p_value: Optional[float] = None
    n_control: int
    n_treatment: int


class AnalysisReport(BaseModel):
    exp_id: str
    status: str  # "VALID" | "INVALID" | "INCONCLUSIVE"
    srm: Optional[dict] = None
    frequentist: Optional[FrequentistResult] = None
    bayesian: Optional[BayesianResult] = None
    effect_size_cohens_d: Optional[float] = None
    segments: list[SegmentResult] = Field(default_factory=list)
    narrative: str = ""
    recommended_extension_days: Optional[int] = None
