from __future__ import annotations
import json
from xpagent.claude_cli import call_claude
from xpagent.models.brief import ExperimentBrief
from xpagent.tools.design import (
    validate_hypothesis,
    suggest_metrics,
    calculate_sample_size,
    estimate_runtime,
    generate_brief,
)


class DesignAgent:
    def run(self, hypothesis: str) -> ExperimentBrief:
        validation = validate_hypothesis(hypothesis)
        if not validation.is_valid:
            raise ValueError(f"validation_failed: {'; '.join(validation.gaps)}")

        metrics = suggest_metrics(hypothesis)
        n = calculate_sample_size(baseline_rate=0.05, mde=0.05)
        days = estimate_runtime(sample_size=n, daily_traffic=10000)

        risks_prompt = (
            f"List 2-3 experiment risks for this hypothesis as a JSON array of strings. "
            f"Return ONLY the JSON array, no other text.\n\nHypothesis: {hypothesis}\n"
            f"Primary metric: {metrics.primary_metric}"
        )
        raw = call_claude(risks_prompt)
        try:
            risks = json.loads(raw)
            if not isinstance(risks, list):
                risks = []
        except Exception:
            risks = [raw] if raw else []

        return generate_brief(
            hypothesis=hypothesis,
            primary_metric=metrics.primary_metric,
            guardrail_metrics=metrics.guardrail_metrics,
            mde=0.05,
            baseline_rate=0.05,
            daily_traffic=10000,
            risks=risks,
        )
