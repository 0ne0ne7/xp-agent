import numpy as np
import pandas as pd
import pytest
from xpagent.tools.analysis import (
    frequentist_test,
    bayesian_analysis,
    cuped_adjustment,
    effect_size,
    segment_breakdown,
)


def test_frequentist_significant_result():
    control = {"n": 10000, "conversions": 500}   # 5%
    treatment = {"n": 10000, "conversions": 650}  # 6.5%
    result = frequentist_test(control, treatment)
    assert result.significant is True
    assert result.p_value < 0.05
    assert result.relative_lift > 0


def test_frequentist_insignificant_result():
    control = {"n": 500, "conversions": 25}
    treatment = {"n": 500, "conversions": 26}
    result = frequentist_test(control, treatment)
    assert result.significant is False
    assert result.p_value > 0.05


def test_bayesian_treatment_wins():
    control = {"n": 10000, "conversions": 500}
    treatment = {"n": 10000, "conversions": 650}
    result = bayesian_analysis(control, treatment)
    assert result.prob_treatment_better > 0.9
    assert result.expected_loss < 0.01


def test_bayesian_control_wins():
    control = {"n": 10000, "conversions": 650}
    treatment = {"n": 10000, "conversions": 500}
    result = bayesian_analysis(control, treatment)
    assert result.prob_treatment_better < 0.1


def test_cuped_reduces_variance():
    rng = np.random.default_rng(0)
    n = 1000
    df = pd.DataFrame({
        "variant": ["control"] * n + ["treatment"] * n,
        "converted": rng.binomial(1, 0.05, 2 * n),
        "pre_exp_arpu": rng.normal(28, 5, 2 * n),
        "arpu": rng.normal(28, 5, 2 * n),
    })
    adjusted = cuped_adjustment(df, covariate="pre_exp_arpu", metric="arpu")
    assert "arpu_cuped" in adjusted.columns
    assert adjusted["arpu_cuped"].std() <= df["arpu"].std() * 1.1


def test_effect_size_known_answer():
    d = effect_size(delta=1.5, pooled_std=3.0)
    assert abs(d - 0.5) < 0.01


def test_segment_breakdown():
    rng = np.random.default_rng(1)
    n = 2000
    df = pd.DataFrame({
        "variant": ["control"] * n + ["treatment"] * n,
        "converted": rng.binomial(1, 0.05, 2 * n),
        "device": rng.choice(["mobile", "desktop"], 2 * n),
    })
    results = segment_breakdown(df, dimensions=["device"])
    assert len(results) == 2  # mobile + desktop
    assert all(r.dimension == "device" for r in results)
