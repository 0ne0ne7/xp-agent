from __future__ import annotations
from xpagent.models.decision import BusinessImpact, BreachAssessment, SensitivityResult
from xpagent.models.health import GuardrailStatus


def calculate_business_impact(
    relative_lift: float,
    baseline_conversion: float,
    annual_traffic: int,
    revenue_per_conversion: float,
) -> BusinessImpact:
    incremental_conversions = annual_traffic * baseline_conversion * relative_lift
    annual_uplift = incremental_conversions * revenue_per_conversion
    return BusinessImpact(
        annual_uplift_gbp=annual_uplift,
        monthly_uplift_gbp=annual_uplift / 12,
        affected_users_annual=annual_traffic,
    )


def assess_guardrail_breach(
    guardrails: dict[str, GuardrailStatus],
    thresholds: dict,
) -> BreachAssessment:
    breached = [m for m, s in guardrails.items() if s in (GuardrailStatus.RED, GuardrailStatus.AMBER)]
    reds = [m for m, s in guardrails.items() if s == GuardrailStatus.RED]
    severity = "NONE" if not breached else ("MAJOR" if reds else "MINOR")
    return BreachAssessment(
        any_breach=len(breached) > 0,
        breached_metrics=breached,
        severity=severity,
    )


def sensitivity_check(
    base_annual_uplift_gbp: float,
    decay_scenarios: list[float] | None = None,
) -> SensitivityResult:
    if decay_scenarios is None:
        decay_scenarios = [0.2, 0.5]
    d20 = decay_scenarios[0] if len(decay_scenarios) > 0 else 0.2
    d50 = decay_scenarios[1] if len(decay_scenarios) > 1 else 0.5
    return SensitivityResult(
        base_annual_uplift_gbp=base_annual_uplift_gbp,
        at_20pct_decay_gbp=base_annual_uplift_gbp * (1 - d20),
        at_50pct_decay_gbp=base_annual_uplift_gbp * (1 - d50),
        break_even_decay_pct=1.0,
    )
