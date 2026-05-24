import pytest
from xpagent.tools.health import (
    check_srm,
    monitor_guardrails,
    detect_novelty_effect,
    sequential_test,
)


def test_check_srm_clean_split():
    result = check_srm(control_n=5000, treatment_n=5000, expected_split=0.5)
    assert result.status == "OK"
    assert result.p_value > 0.05


def test_check_srm_detects_imbalance():
    result = check_srm(control_n=5000, treatment_n=7500, expected_split=0.5)
    assert result.status == "SRM_DETECTED"
    assert result.p_value < 0.01


def test_monitor_guardrails_all_green():
    metrics = {"arpu": 28.5, "return_rate": 0.03}
    thresholds = {"arpu": {"min": 25.0}, "return_rate": {"max": 0.05}}
    result = monitor_guardrails(metrics, thresholds)
    assert result["arpu"].value == "GREEN"
    assert result["return_rate"].value == "GREEN"


def test_monitor_guardrails_breach_is_red():
    metrics = {"arpu": 22.0, "return_rate": 0.03}
    thresholds = {"arpu": {"min": 25.0}, "return_rate": {"max": 0.05}}
    result = monitor_guardrails(metrics, thresholds)
    assert result["arpu"].value == "RED"


def test_detect_novelty_effect_not_present():
    week1 = {"lift": 0.05, "n": 3000}
    week2 = {"lift": 0.048, "n": 3000}
    result = detect_novelty_effect(week1, week2)
    assert result.detected is False


def test_detect_novelty_effect_detected():
    week1 = {"lift": 0.15, "n": 3000}
    week2 = {"lift": 0.02, "n": 3000}
    result = detect_novelty_effect(week1, week2)
    assert result.detected is True


def test_sequential_test_no_stop():
    result = sequential_test(cumulative_n=500, cumulative_conversions_c=25,
                              cumulative_conversions_t=27, total_n_planned=12000,
                              alpha=0.05, boundary="obf")
    assert result.recommended is False


def test_sequential_test_stop_on_significance():
    result = sequential_test(cumulative_n=12000, cumulative_conversions_c=550,
                              cumulative_conversions_t=750, total_n_planned=12000,
                              alpha=0.05, boundary="obf")
    assert result.recommended is True
