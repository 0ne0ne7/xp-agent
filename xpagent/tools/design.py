from __future__ import annotations
import math
import re
import uuid
from datetime import datetime, timezone

import numpy as np
from scipy.stats import norm

from xpagent.models.brief import ExperimentBrief, MetricSuggestion, ValidationResult

_SMART_PATTERNS = {
    "specific": [
        r"\b(checkout|landing|homepage|product page|cart|search|navigation)\b",
        r"\b(button|banner|copy|image|layout|price|discount|offer)\b",
        r"\b(increase|decrease|reduce|improve|boost|lower)\b",
    ],
    "measurable": [
        r"\b\d+(\.\d+)?%\b",
        r"\b(conversion|revenue|click|open|retention|churn|arpu|ltv|nps)\b",
        r"\b(rate|count|amount|score|value)\b",
    ],
    "achievable": [
        r"\b(upsell|cross.sell|social proof|personaliz|recommend|simplif)\b",
        r"\b(5|10|15|20)\s*%\b",
    ],
    "relevant": [
        r"\b(revenue|conversion|retention|customer|user|sales|growth)\b",
    ],
    "time_bound": [
        r"\b(\d+)\s*(day|week|month)\b",
        r"\bwithin\b",
    ],
}

_METRIC_MAP = {
    "conversion": ("checkout_conversion_rate", ["arpu", "return_rate", "cart_abandonment_rate"]),
    "upsell": ("upsell_conversion_rate", ["arpu", "return_rate"]),
    "revenue": ("revenue_per_user", ["conversion_rate", "return_rate"]),
    "click": ("click_through_rate", ["bounce_rate", "time_on_page"]),
    "retention": ("30_day_retention_rate", ["churn_rate", "arpu"]),
    "engagement": ("session_duration_seconds", ["bounce_rate", "pages_per_session"]),
    "open": ("email_open_rate", ["click_through_rate", "unsubscribe_rate"]),
    "signup": ("signup_conversion_rate", ["arpu", "return_rate"]),
}


def validate_hypothesis(text: str) -> ValidationResult:
    text_lower = text.lower()
    scores: dict[str, bool] = {}
    for criterion, patterns in _SMART_PATTERNS.items():
        scores[criterion] = any(re.search(p, text_lower) for p in patterns)

    gaps = []
    if not scores["specific"]:
        gaps.append("Not specific enough — name the surface or change being made")
    if not scores["measurable"]:
        gaps.append("No measurable outcome — specify a metric and target magnitude")
    if not scores["relevant"]:
        gaps.append("Relevance unclear — link the change to a business outcome")

    is_valid = len(gaps) == 0
    suggestion = (
        None if is_valid
        else "Try: '[Change] on [surface] will [increase/decrease] [metric] by [X%] for [audience]'"
    )
    return ValidationResult(is_valid=is_valid, smart_scores=scores, gaps=gaps, suggestion=suggestion)


def suggest_metrics(hypothesis: str) -> MetricSuggestion:
    h = hypothesis.lower()
    for keyword, (primary, guardrails) in _METRIC_MAP.items():
        if keyword in h:
            return MetricSuggestion(
                primary_metric=primary,
                guardrail_metrics=guardrails[:2],
                rationale=f"Hypothesis mentions '{keyword}' — tracking {primary} as primary outcome.",
            )
    return MetricSuggestion(
        primary_metric="conversion_rate",
        guardrail_metrics=["arpu", "return_rate"],
        rationale="No specific metric keyword found — defaulting to conversion_rate.",
    )


def calculate_sample_size(
    baseline_rate: float,
    mde: float,
    power: float = 0.8,
    alpha: float = 0.05,
) -> int:
    p1 = baseline_rate
    p2 = baseline_rate + mde
    z_alpha = norm.ppf(1 - alpha / 2)
    z_beta = norm.ppf(power)
    numerator = (z_alpha + z_beta) ** 2 * p1 * (1 - p1) * 2
    denominator = (p2 - p1) ** 2
    return int(np.ceil(numerator / denominator))


def estimate_runtime(sample_size: int, daily_traffic: int) -> int:
    daily_per_variant = daily_traffic // 2
    return math.ceil(sample_size / daily_per_variant)


def generate_brief(
    hypothesis: str,
    primary_metric: str,
    guardrail_metrics: list[str],
    mde: float,
    baseline_rate: float,
    daily_traffic: int,
    risks: list[str] | None = None,
) -> ExperimentBrief:
    n = calculate_sample_size(baseline_rate=baseline_rate, mde=mde)
    days = estimate_runtime(sample_size=n, daily_traffic=daily_traffic)
    exp_id = f"exp_{uuid.uuid4().hex[:6]}"
    return ExperimentBrief(
        exp_id=exp_id,
        hypothesis=hypothesis,
        primary_metric=primary_metric,
        guardrail_metrics=guardrail_metrics,
        mde=mde,
        sample_size_per_variant=n,
        estimated_runtime_days=days,
        risks=risks or [],
    )
