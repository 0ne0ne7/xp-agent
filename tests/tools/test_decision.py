import pytest
from xpagent.tools.decision import (
    calculate_business_impact,
    assess_guardrail_breach,
    sensitivity_check,
)
from xpagent.models.health import GuardrailStatus


def test_business_impact_calculation():
    result = calculate_business_impact(
        relative_lift=0.05,
        baseline_conversion=0.05,
        annual_traffic=100_000,
        revenue_per_conversion=240.0,
    )
    # 100k * 0.05 * 0.05 * £240 = £60,000
    assert abs(result.annual_uplift_gbp - 60_000) < 100
    assert result.monthly_uplift_gbp == pytest.approx(result.annual_uplift_gbp / 12, rel=0.01)


def test_no_guardrail_breach():
    guardrails = {"arpu": GuardrailStatus.GREEN, "return_rate": GuardrailStatus.GREEN}
    result = assess_guardrail_breach(guardrails, thresholds={})
    assert result.any_breach is False
    assert result.severity == "NONE"


def test_guardrail_breach_detected():
    guardrails = {"arpu": GuardrailStatus.RED, "return_rate": GuardrailStatus.GREEN}
    result = assess_guardrail_breach(guardrails, thresholds={})
    assert result.any_breach is True
    assert "arpu" in result.breached_metrics
    assert result.severity == "MAJOR"


def test_sensitivity_check():
    result = sensitivity_check(
        base_annual_uplift_gbp=100_000,
        decay_scenarios=[0.2, 0.5],
    )
    assert result.at_20pct_decay_gbp == pytest.approx(80_000)
    assert result.at_50pct_decay_gbp == pytest.approx(50_000)
    assert 0 < result.break_even_decay_pct <= 1.0
