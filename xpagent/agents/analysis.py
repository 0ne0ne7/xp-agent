from __future__ import annotations
import json
import pandas as pd
import anthropic
from xpagent.models.analysis import AnalysisReport, FrequentistResult, BayesianResult
from xpagent.models.brief import ExperimentBrief
from xpagent.tools.health import check_srm
from xpagent.tools.analysis import frequentist_test, bayesian_analysis, effect_size, segment_breakdown

_TOOLS = [
    {
        "name": "check_srm",
        "description": "Final SRM check before drawing conclusions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "control_n": {"type": "integer"},
                "treatment_n": {"type": "integer"},
                "expected_split": {"type": "number"},
            },
            "required": ["control_n", "treatment_n"],
        },
    },
    {
        "name": "frequentist_test",
        "description": "Two-proportion z-test: p-value, 95% CI, relative lift.",
        "input_schema": {
            "type": "object",
            "properties": {
                "control_n": {"type": "integer"},
                "control_conversions": {"type": "integer"},
                "treatment_n": {"type": "integer"},
                "treatment_conversions": {"type": "integer"},
            },
            "required": ["control_n", "control_conversions", "treatment_n", "treatment_conversions"],
        },
    },
    {
        "name": "bayesian_analysis",
        "description": "Bayesian analysis: P(treatment > control), expected loss.",
        "input_schema": {
            "type": "object",
            "properties": {
                "control_n": {"type": "integer"},
                "control_conversions": {"type": "integer"},
                "treatment_n": {"type": "integer"},
                "treatment_conversions": {"type": "integer"},
            },
            "required": ["control_n", "control_conversions", "treatment_n", "treatment_conversions"],
        },
    },
    {
        "name": "compute_effect_size",
        "description": "Cohen's d effect size.",
        "input_schema": {
            "type": "object",
            "properties": {
                "delta": {"type": "number"},
                "pooled_std": {"type": "number"},
            },
            "required": ["delta", "pooled_std"],
        },
    },
]

_SYSTEM = """You are an A/B experiment analysis expert. Given data summaries:
1. Check for SRM — if detected, set status INVALID and stop (do not run stat tests).
2. Run frequentist test.
3. Run Bayesian analysis.
4. Compute effect size (use delta = absolute conversion rate difference, pooled_std = 0.05 if unsure).
5. Write a concise narrative summarising results."""


class AnalysisAgent:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.model = "claude-sonnet-4-6"

    def _dispatch(self, name: str, args: dict):
        if name == "check_srm":
            return check_srm(args["control_n"], args["treatment_n"], args.get("expected_split", 0.5))
        if name == "frequentist_test":
            return frequentist_test(
                {"n": args["control_n"], "conversions": args["control_conversions"]},
                {"n": args["treatment_n"], "conversions": args["treatment_conversions"]},
            )
        if name == "bayesian_analysis":
            return bayesian_analysis(
                {"n": args["control_n"], "conversions": args["control_conversions"]},
                {"n": args["treatment_n"], "conversions": args["treatment_conversions"]},
            )
        if name == "compute_effect_size":
            return effect_size(args["delta"], args["pooled_std"])
        raise ValueError(f"Unknown tool: {name}")

    def run(self, brief: ExperimentBrief, data: pd.DataFrame) -> AnalysisReport:
        ctrl = data[data["variant"] == "control"]
        trt = data[data["variant"] == "treatment"]
        summary = (
            f"Experiment: {brief.exp_id}\n"
            f"Primary metric: {brief.primary_metric}\n"
            f"Control: n={len(ctrl)}, conversions={int(ctrl['converted'].sum())}\n"
            f"Treatment: n={len(trt)}, conversions={int(trt['converted'].sum())}\n"
        )
        messages = [{"role": "user", "content": summary}]
        srm_result = freq_result = bayes_result = cohens_d = None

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
                    if block.name == "check_srm":
                        srm_result = result
                    elif block.name == "frequentist_test":
                        freq_result = result
                    elif block.name == "bayesian_analysis":
                        bayes_result = result
                    elif block.name == "compute_effect_size":
                        cohens_d = result
                    serialised = (
                        result.model_dump_json() if hasattr(result, "model_dump_json")
                        else json.dumps(result)
                    )
                    tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": serialised})
                messages.append({"role": "user", "content": tool_results})
            elif response.stop_reason == "end_turn":
                narrative = " ".join(b.text for b in response.content if hasattr(b, "text"))
                srm_detected = srm_result and srm_result.status == "SRM_DETECTED"
                if srm_detected:
                    status = "INVALID"
                elif freq_result and freq_result.significant:
                    status = "VALID"
                else:
                    status = "INCONCLUSIVE"
                segments = segment_breakdown(data, dimensions=["device"]) if not srm_detected and "device" in data.columns else []
                return AnalysisReport(
                    exp_id=brief.exp_id,
                    status=status,
                    srm=srm_result.model_dump() if srm_result else None,
                    frequentist=freq_result,
                    bayesian=bayes_result,
                    effect_size_cohens_d=cohens_d,
                    segments=segments,
                    narrative=narrative,
                )
