import json
from xpagent.models.brief import ValidationResult, MetricSuggestion, ExperimentBrief
from xpagent.models.health import SRMResult, GuardrailStatus, NoveltyResult, StoppingDecision, HealthReport
from xpagent.models.analysis import FrequentistResult, BayesianResult, AnalysisReport
from xpagent.models.decision import BusinessImpact, BreachAssessment, SensitivityResult, DecisionReport
from xpagent.models.learning import LearningCard


def test_experiment_brief_round_trips():
    brief = ExperimentBrief(
        exp_id="exp_001",
        hypothesis="Social proof on checkout increases upsell conversion",
        primary_metric="checkout_conversion_rate",
        guardrail_metrics=["arpu", "return_rate"],
        mde=0.05,
        sample_size_per_variant=12400,
        estimated_runtime_days=14,
    )
    data = brief.model_dump()
    restored = ExperimentBrief(**data)
    assert restored.exp_id == "exp_001"
    assert restored.traffic_split == "50/50"


def test_health_report_status_values():
    report = HealthReport(
        date="2026-05-25",
        overall_status="AMBER",
        srm=SRMResult(status="OK", p_value=0.43, control_n=5000, treatment_n=5010, expected_split=0.5),
        guardrails={"arpu": GuardrailStatus.GREEN, "return_rate": GuardrailStatus.AMBER},
        novelty_effect=NoveltyResult(detected=False),
        early_stop=StoppingDecision(recommended=False, reason="insufficient power"),
        actions=["Monitor return_rate daily"],
    )
    assert report.overall_status == "AMBER"


def test_decision_report_recommendation_values():
    from xpagent.models.decision import Recommendation
    assert Recommendation.SHIP == "SHIP"
    assert Recommendation.DO_NOT_SHIP == "DO_NOT_SHIP"
    assert Recommendation.EXTEND == "EXTEND"


def test_brief_json_serializable():
    brief = ExperimentBrief(
        exp_id="exp_json",
        hypothesis="test",
        primary_metric="conversion_rate",
        guardrail_metrics=["arpu"],
        mde=0.05,
        sample_size_per_variant=10000,
        estimated_runtime_days=14,
    )
    # model_dump(mode='json') converts datetime to ISO string
    dumped = brief.model_dump(mode='json')
    serialized = json.dumps(dumped)  # Must not raise
    assert "exp_json" in serialized
