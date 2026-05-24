from __future__ import annotations
import json
import anthropic
from xpagent.models.analysis import AnalysisReport
from xpagent.models.decision import DecisionReport, Recommendation
from xpagent.models.health import GuardrailStatus
from xpagent.tools.decision import calculate_business_impact, assess_guardrail_breach, sensitivity_check

_TOOLS = [
    {
        "name": "calculate_business_impact",
        "description": "Calculate annual and monthly GBP uplift.",
        "input_schema": {
            "type": "object",
            "properties": {
                "relative_lift": {"type": "number"},
                "baseline_conversion": {"type": "number"},
                "annual_traffic": {"type": "integer"},
                "revenue_per_conversion": {"type": "number"},
            },
            "required": ["relative_lift", "baseline_conversion", "annual_traffic", "revenue_per_conversion"],
        },
    },
    {
        "name": "assess_guardrail_breach",
        "description": "Check if any guardrail is breached. RED or AMBER counts as breach.",
        "input_schema": {
            "type": "object",
            "properties": {
                "guardrail_statuses": {
                    "type": "object",
                    "additionalProperties": {"type": "string", "enum": ["GREEN", "AMBER", "RED"]},
                }
            },
            "required": ["guardrail_statuses"],
        },
    },
    {
        "name": "sensitivity_check",
        "description": "Compute uplift at 20% and 50% effect decay.",
        "input_schema": {
            "type": "object",
            "properties": {"base_annual_uplift_gbp": {"type": "number"}},
            "required": ["base_annual_uplift_gbp"],
        },
    },
]

_SYSTEM = """You are an A/B experiment decision expert.
Given analysis results:
1. Assess guardrail breach — if any RED, recommendation MUST be DO_NOT_SHIP regardless of primary metric.
2. If analysis status is INCONCLUSIVE, recommendation is EXTEND.
3. If analysis status is INVALID (SRM), recommendation is DO_NOT_SHIP.
4. Otherwise calculate business impact (use baseline_conversion=0.05, annual_traffic=500000, revenue_per_conversion=240 if not specified).
5. Run sensitivity check.
6. Make SHIP or DO_NOT_SHIP recommendation with clear reasoning."""


class DecisionAgent:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.model = "claude-sonnet-4-6"

    def _dispatch(self, name: str, args: dict):
        if name == "calculate_business_impact":
            return calculate_business_impact(**args)
        if name == "assess_guardrail_breach":
            statuses = {k: GuardrailStatus(v) for k, v in args["guardrail_statuses"].items()}
            return assess_guardrail_breach(statuses, thresholds={})
        if name == "sensitivity_check":
            return sensitivity_check(**args)
        raise ValueError(f"Unknown tool: {name}")

    def run(self, analysis: AnalysisReport, business_context: dict | None = None) -> DecisionReport:
        ctx = business_context or {}
        freq_summary = analysis.frequentist.model_dump() if analysis.frequentist else "N/A"
        bayes_summary = analysis.bayesian.model_dump() if analysis.bayesian else "N/A"
        summary = (
            f"Analysis status: {analysis.status}\n"
            f"Frequentist: {freq_summary}\n"
            f"Bayesian: {bayes_summary}\n"
            f"Business context: {ctx}\n"
        )
        messages = [{"role": "user", "content": summary}]
        impact = breach = sensitivity = None

        while True:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=_SYSTEM,
                tools=_TOOLS,
                messages=messages,
            )
            if response.stop_reason == "tool_use":
                messages.append({"role": "assistant", "content": response.content})
                tool_results = []
                for block in response.content:
                    if block.type != "tool_use":
                        continue
                    result = self._dispatch(block.name, block.input)
                    if block.name == "calculate_business_impact":
                        impact = result
                    elif block.name == "assess_guardrail_breach":
                        breach = result
                    elif block.name == "sensitivity_check":
                        sensitivity = result
                    serialised = result.model_dump_json() if hasattr(result, "model_dump_json") else json.dumps(result)
                    tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": serialised})
                messages.append({"role": "user", "content": tool_results})
            elif response.stop_reason == "end_turn":
                reasoning = " ".join(b.text for b in response.content if hasattr(b, "text"))
                # Determine recommendation based on analysis status and guardrail breach
                if analysis.status == "INVALID":
                    recommendation = Recommendation.DO_NOT_SHIP
                elif analysis.status == "INCONCLUSIVE":
                    recommendation = Recommendation.EXTEND
                elif breach and breach.severity == "MAJOR":
                    recommendation = Recommendation.DO_NOT_SHIP
                elif analysis.frequentist and analysis.frequentist.significant:
                    recommendation = Recommendation.SHIP
                else:
                    recommendation = Recommendation.EXTEND
                return DecisionReport(
                    exp_id=analysis.exp_id,
                    recommendation=recommendation,
                    confidence="high" if recommendation == Recommendation.SHIP else "low",
                    reasoning=reasoning,
                    estimated_annual_impact_gbp=impact.annual_uplift_gbp if impact else None,
                )
