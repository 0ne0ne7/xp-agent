import pytest
from xpagent.tools.design import (
    validate_hypothesis,
    suggest_metrics,
    calculate_sample_size,
    estimate_runtime,
    generate_brief,
)


# --- validate_hypothesis ---

def test_valid_hypothesis_passes():
    result = validate_hypothesis(
        "Showing social proof on checkout will increase broadband upsell conversion rate by 5% within 14 days"
    )
    assert result.is_valid is True
    assert result.gaps == []


def test_vague_hypothesis_fails():
    result = validate_hypothesis("Make checkout better")
    assert result.is_valid is False
    assert len(result.gaps) >= 2


def test_unmeasurable_hypothesis_fails():
    result = validate_hypothesis("Improve customer happiness")
    assert result.is_valid is False
    assert any("measur" in g.lower() for g in result.gaps)


# --- suggest_metrics ---

def test_suggest_metrics_conversion_keyword():
    result = suggest_metrics("social proof on checkout will increase upsell conversion")
    assert result.primary_metric == "checkout_conversion_rate"
    assert len(result.guardrail_metrics) >= 2


def test_suggest_metrics_revenue_keyword():
    result = suggest_metrics("dynamic pricing will increase revenue per user")
    assert "revenue" in result.primary_metric.lower()


# --- calculate_sample_size ---

def test_sample_size_known_answer():
    # Two-proportion z-test: p1=0.05, p2=0.10, power=0.8, alpha=0.05 → ~290
    n = calculate_sample_size(baseline_rate=0.05, mde=0.05, power=0.8, alpha=0.05)
    assert 250 <= n <= 350


def test_sample_size_smaller_mde_needs_more():
    n_small = calculate_sample_size(baseline_rate=0.05, mde=0.01)
    n_large = calculate_sample_size(baseline_rate=0.05, mde=0.05)
    assert n_small > n_large


# --- estimate_runtime ---

def test_estimate_runtime():
    days = estimate_runtime(sample_size=10000, daily_traffic=5000)
    # Need 10000 per variant, 5000/day split 50/50 → 2500 per variant per day → 4 days
    assert days == 4


def test_estimate_runtime_rounds_up():
    days = estimate_runtime(sample_size=10001, daily_traffic=5000)
    assert days == 5


# --- generate_brief ---

def test_generate_brief_creates_exp_id():
    brief = generate_brief(
        hypothesis="Social proof increases conversion",
        primary_metric="checkout_conversion_rate",
        guardrail_metrics=["arpu", "return_rate"],
        mde=0.05,
        baseline_rate=0.05,
        daily_traffic=10000,
    )
    assert brief.exp_id.startswith("exp_")
    assert brief.sample_size_per_variant > 0
    assert brief.estimated_runtime_days > 0
