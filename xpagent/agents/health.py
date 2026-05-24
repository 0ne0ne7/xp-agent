from __future__ import annotations
import json
from datetime import date
import pandas as pd
import anthropic
from xpagent.models.brief import ExperimentBrief
from xpagent.models.health import GuardrailStatus, HealthReport, SRMResult, NoveltyResult, StoppingDecision
from xpagent.tools.health import check_srm, monitor_guardrails, detect_novelty_effect, sequential_test

_TOOLS = [
    {
        "name": "check_srm",
        "description": "Chi-square SRM check on traffic split.",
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
        "name": "monitor_guardrails",
        "description": "RED/AMBER/GREEN status per guardrail metric.",
        "input_schema": {
            "type": "object",
            "properties": {
                "metrics": {"type": "object"},
                "thresholds": {"type": "object"},
            },
            "required": ["metrics", "thresholds"],
        },
    },
    {
        "name": "detect_novelty_effect",
        "description": "Flag inflated week-1 lift vs week-2.",
        "input_schema": {
            "type": "object",
            "properties": {
                "week1_lift": {"type": "number"},
                "week2_lift": {"type": "number"},
                "week1_n": {"type": "integer"},
                "week2_n": {"type": "integer"},
            },
            "required": ["week1_lift", "week2_lift", "week1_n", "week2_n"],
        },
    },
    {
        "name": "sequential_test",
        "description": "O'Brien-Fleming safe early-stop check.",
        "input_schema": {
            "type": "object",
            "properties": {
                "cumulative_n": {"type": "integer"},
                "cumulative_conversions_c": {"type": "integer"},
                "cumulative_conversions_t": {"type": "integer"},
                "total_n_planned": {"type": "integer"},
            },
            "required": ["cumulative_n", "cumulative_conversions_c", "cumulative_conversions_t", "total_n_planned"],
        },
    },
]

_SYSTEM = """You are an A/B experiment health monitor.
Given a daily data snapshot:
1. Check SRM — if detected, set overall_status=PAUSED and stop other checks.
2. Monitor guardrail metrics with thresholds: arpu min=25, return_rate max=0.05.
3. Detect novelty effect using week1/week2 lift.
4. Run sequential test for safe early-stop.
5. List concrete actions based on findings."""


class HealthAgent:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.model = "claude-sonnet-4-6"

    def _dispatch(self, name: str, args: dict):
        if name == "check_srm":
            return check_srm(args["control_n"], args["treatment_n"], args.get("expected_split", 0.5))
        if name == "monitor_guardrails":
            return monitor_guardrails(args["metrics"], args["thresholds"])
        if name == "detect_novelty_effect":
            return detect_novelty_effect(
                {"lift": args["week1_lift"], "n": args["week1_n"]},
                {"lift": args["week2_lift"], "n": args["week2_n"]},
            )
        if name == "sequential_test":
            return sequential_test(**args)
        raise ValueError(f"Unknown tool: {name}")

    def run(self, brief: ExperimentBrief, data: pd.DataFrame) -> HealthReport:
        ctrl = data[data["variant"] == "control"]
        trt = data[data["variant"] == "treatment"]
        w1c = data[(data["variant"] == "control") & (data["week"] == 1)] if "week" in data.columns else ctrl
        w2c = data[(data["variant"] == "control") & (data["week"] == 2)] if "week" in data.columns else ctrl
        w1t = data[(data["variant"] == "treatment") & (data["week"] == 1)] if "week" in data.columns else trt
        w2t = data[(data["variant"] == "treatment") & (data["week"] == 2)] if "week" in data.columns else trt
        w1_lift = float(w1t["converted"].mean() - w1c["converted"].mean()) if len(w1c) > 0 and len(w1t) > 0 else 0.0
        w2_lift = float(w2t["converted"].mean() - w2c["converted"].mean()) if len(w2c) > 0 and len(w2t) > 0 else 0.0
        summary = (
            f"Experiment: {brief.exp_id}, planned_n_per_variant={brief.sample_size_per_variant}\n"
            f"Control n={len(ctrl)}, Treatment n={len(trt)}\n"
            f"Control conversions={int(ctrl['converted'].sum())}, Treatment conversions={int(trt['converted'].sum())}\n"
            f"Control ARPU={ctrl['arpu'].mean():.2f}, Treatment ARPU={trt['arpu'].mean():.2f}\n"
            f"Week1 lift={w1_lift:.4f}, Week2 lift={w2_lift:.4f}\n"
            f"Week1 n={len(w1c)+len(w1t)}, Week2 n={len(w2c)+len(w2t)}\n"
        )
        messages = [{"role": "user", "content": summary}]
        srm_result = novelty_result = stop_result = None
        guardrail_statuses: dict[str, GuardrailStatus] = {}

        while True:
            response = self.client.messages.create(
                model=self.model, max_tokens=4096, system=_SYSTEM, tools=_TOOLS, messages=messages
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
                    elif block.name == "monitor_guardrails":
                        guardrail_statuses = result
                    elif block.name == "detect_novelty_effect":
                        novelty_result = result
                    elif block.name == "sequential_test":
                        stop_result = result
                    serialised = result.model_dump_json() if hasattr(result, "model_dump_json") else json.dumps(result)
                    tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": serialised})
                messages.append({"role": "user", "content": tool_results})
            elif response.stop_reason == "end_turn":
                actions = [b.text for b in response.content if hasattr(b, "text")]
                srm_detected = srm_result and srm_result.status == "SRM_DETECTED"
                any_red = any(s == GuardrailStatus.RED for s in guardrail_statuses.values())
                any_amber = any(s == GuardrailStatus.AMBER for s in guardrail_statuses.values())
                overall = "PAUSED" if srm_detected else ("RED" if any_red else ("AMBER" if any_amber else "GREEN"))
                return HealthReport(
                    date=date.today().isoformat(),
                    overall_status=overall,
                    srm=srm_result or SRMResult(status="OK", p_value=1.0, control_n=len(ctrl), treatment_n=len(trt), expected_split=0.5),
                    guardrails=guardrail_statuses or {},
                    novelty_effect=novelty_result or NoveltyResult(detected=False),
                    early_stop=stop_result or StoppingDecision(recommended=False, reason="not checked"),
                    actions=actions,
                )
