from __future__ import annotations
from xpagent.claude_cli import call_claude
from xpagent.models.analysis import AnalysisReport
from xpagent.models.decision import DecisionReport, Recommendation
from xpagent.tools.decision import calculate_business_impact, sensitivity_check


class DecisionAgent:
    def run(self, analysis: AnalysisReport, business_context: dict | None = None) -> DecisionReport:
        ctx = business_context or {}

        if analysis.status == "INVALID":
            return DecisionReport(
                exp_id=analysis.exp_id,
                recommendation=Recommendation.DO_NOT_SHIP,
                confidence="high",
                reasoning="SRM detected — traffic allocation invalid. Fix before re-running.",
            )
        if analysis.status == "INCONCLUSIVE":
            return DecisionReport(
                exp_id=analysis.exp_id,
                recommendation=Recommendation.EXTEND,
                confidence="medium",
                reasoning="Insufficient power to detect effect. Extend experiment duration.",
            )

        freq = analysis.frequentist
        recommendation = Recommendation.SHIP if (freq and freq.significant) else Recommendation.EXTEND

        impact = calculate_business_impact(
            relative_lift=freq.relative_lift if freq else 0.0,
            baseline_conversion=ctx.get("baseline_conversion", 0.05),
            annual_traffic=ctx.get("annual_traffic", 500_000),
            revenue_per_conversion=ctx.get("revenue_per_conversion", 240.0),
        )
        sensitivity = sensitivity_check(impact.annual_uplift_gbp)

        reasoning = call_claude(
            f"Write a 2-sentence ship/kill recommendation for a product team.\n"
            f"Result: {recommendation.value}\n"
            f"p-value: {freq.p_value:.4f if freq else 'N/A'}, "
            f"relative lift: {freq.relative_lift:.2%if freq else 'N/A'}\n"
            f"Annual uplift: £{impact.annual_uplift_gbp:,.0f} "
            f"(£{sensitivity.at_20pct_decay_gbp:,.0f} at 20% decay)\n"
            f"Bayesian P(win): {analysis.bayesian.prob_treatment_better:.2% if analysis.bayesian else 'N/A'}"
        )

        return DecisionReport(
            exp_id=analysis.exp_id,
            recommendation=recommendation,
            confidence="high" if recommendation == Recommendation.SHIP else "medium",
            reasoning=reasoning,
            estimated_annual_impact_gbp=impact.annual_uplift_gbp,
        )
