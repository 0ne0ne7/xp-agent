from __future__ import annotations
import numpy as np
from scipy.stats import chi2, norm
from xpagent.models.health import GuardrailStatus, NoveltyResult, SRMResult, StoppingDecision


def check_srm(control_n: int, treatment_n: int, expected_split: float = 0.5) -> SRMResult:
    total = control_n + treatment_n
    expected_c = total * expected_split
    expected_t = total * (1 - expected_split)
    chi2_stat = (control_n - expected_c) ** 2 / expected_c + (treatment_n - expected_t) ** 2 / expected_t
    p_value = float(1 - chi2.cdf(chi2_stat, df=1))
    return SRMResult(
        status="SRM_DETECTED" if p_value < 0.01 else "OK",
        p_value=p_value,
        control_n=control_n,
        treatment_n=treatment_n,
        expected_split=expected_split,
    )


def monitor_guardrails(
    metrics: dict[str, float],
    thresholds: dict[str, dict],
) -> dict[str, GuardrailStatus]:
    result = {}
    for metric, value in metrics.items():
        t = thresholds.get(metric, {})
        min_val = t.get("min")
        max_val = t.get("max")
        amber_pct = t.get("amber_pct", 0.1)
        if min_val is not None and value < min_val:
            status = GuardrailStatus.RED if value < min_val * (1 - amber_pct) else GuardrailStatus.AMBER
        elif max_val is not None and value > max_val:
            status = GuardrailStatus.RED if value > max_val * (1 + amber_pct) else GuardrailStatus.AMBER
        else:
            status = GuardrailStatus.GREEN
        result[metric] = status
    return result


def detect_novelty_effect(
    week1: dict[str, float],
    week2: dict[str, float],
    threshold_ratio: float = 2.0,
) -> NoveltyResult:
    w1_lift = week1["lift"]
    w2_lift = week2["lift"]
    if w2_lift == 0:
        detected = w1_lift > 0.05
    else:
        detected = abs(w1_lift) > 0 and abs(w1_lift / w2_lift) > threshold_ratio
    return NoveltyResult(
        detected=detected,
        week1_lift=w1_lift,
        week2_lift=w2_lift,
        notes="Week 1 lift significantly higher than week 2 — possible novelty effect." if detected else None,
    )


def _obf_boundary(fraction_complete: float, alpha: float) -> float:
    return 2 * (1 - norm.cdf(norm.ppf(1 - alpha / 2) / fraction_complete ** 0.5))


def sequential_test(
    cumulative_n: int,
    cumulative_conversions_c: int,
    cumulative_conversions_t: int,
    total_n_planned: int,
    alpha: float = 0.05,
    boundary: str = "obf",
) -> StoppingDecision:
    fraction = cumulative_n / total_n_planned
    if fraction < 0.1:
        return StoppingDecision(recommended=False, reason="Too early — less than 10% of planned n reached.")

    n_half = cumulative_n // 2
    p_c = cumulative_conversions_c / n_half if n_half > 0 else 0
    p_t = cumulative_conversions_t / n_half if n_half > 0 else 0
    p_pool = (cumulative_conversions_c + cumulative_conversions_t) / cumulative_n
    se = (p_pool * (1 - p_pool) * (2 / n_half)) ** 0.5 if n_half > 0 and p_pool > 0 else 1

    z = abs(p_t - p_c) / se if se > 0 else 0
    alpha_boundary = _obf_boundary(fraction, alpha) if boundary == "obf" else alpha / fraction
    alpha_spent = float(2 * (1 - norm.cdf(z)))

    recommended = alpha_spent <= alpha_boundary
    return StoppingDecision(
        recommended=recommended,
        reason="Significant at OBF boundary — safe to stop." if recommended else f"p={alpha_spent:.3f} > boundary={alpha_boundary:.3f}",
        alpha_spent=alpha_spent,
    )
