from __future__ import annotations
import json
import anthropic
from xpagent.models.brief import ExperimentBrief, ValidationResult, MetricSuggestion
from xpagent.tools.design import (
    validate_hypothesis,
    suggest_metrics,
    calculate_sample_size,
    estimate_runtime,
    generate_brief,
)

_TOOLS = [
    {
        "name": "validate_hypothesis",
        "description": "Score a hypothesis against SMART criteria and return gaps.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "suggest_metrics",
        "description": "Suggest primary metric and guardrail metrics for the hypothesis.",
        "input_schema": {
            "type": "object",
            "properties": {"hypothesis": {"type": "string"}},
            "required": ["hypothesis"],
        },
    },
    {
        "name": "calculate_sample_size",
        "description": "Calculate required sample size per variant using power analysis.",
        "input_schema": {
            "type": "object",
            "properties": {
                "baseline_rate": {"type": "number"},
                "mde": {"type": "number"},
                "power": {"type": "number"},
                "alpha": {"type": "number"},
            },
            "required": ["baseline_rate", "mde"],
        },
    },
    {
        "name": "estimate_runtime",
        "description": "Estimate experiment runtime in days.",
        "input_schema": {
            "type": "object",
            "properties": {
                "sample_size": {"type": "integer"},
                "daily_traffic": {"type": "integer"},
            },
            "required": ["sample_size", "daily_traffic"],
        },
    },
    {
        "name": "generate_brief",
        "description": "Assemble and save the final experiment brief.",
        "input_schema": {
            "type": "object",
            "properties": {
                "hypothesis": {"type": "string"},
                "primary_metric": {"type": "string"},
                "guardrail_metrics": {"type": "array", "items": {"type": "string"}},
                "mde": {"type": "number"},
                "baseline_rate": {"type": "number"},
                "daily_traffic": {"type": "integer"},
                "risks": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["hypothesis", "primary_metric", "guardrail_metrics", "mde", "baseline_rate", "daily_traffic"],
        },
    },
]

_TOOL_FN_MAP = {
    "validate_hypothesis": lambda args: validate_hypothesis(**args),
    "suggest_metrics": lambda args: suggest_metrics(**args),
    "calculate_sample_size": lambda args: calculate_sample_size(**args),
    "estimate_runtime": lambda args: estimate_runtime(**args),
    "generate_brief": lambda args: generate_brief(**args),
}

_SYSTEM = """You are an A/B experiment design expert. Given a hypothesis, you:
1. Call validate_hypothesis — if invalid, explain gaps and stop (do not generate a brief).
2. Call suggest_metrics to identify primary and guardrail metrics.
3. Call calculate_sample_size with baseline_rate=0.05 (or infer from hypothesis) and mde=0.05.
4. Call estimate_runtime with the sample size and daily_traffic=10000.
5. Call generate_brief with all gathered inputs.

Always use tools in this order. Do not skip steps."""


class DesignAgent:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.model = "claude-sonnet-4-6"
        self._brief: ExperimentBrief | None = None
        self._validation_failed: bool = False

    def run(self, hypothesis: str) -> ExperimentBrief:
        self._brief = None
        self._validation_failed = False
        messages = [{"role": "user", "content": hypothesis}]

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
                    fn = _TOOL_FN_MAP[block.name]
                    result = fn(block.input)
                    if block.name == "generate_brief":
                        self._brief = result
                    if block.name == "validate_hypothesis" and not result.is_valid:
                        self._validation_failed = True
                    serialised = (
                        result.model_dump_json()
                        if hasattr(result, "model_dump_json")
                        else json.dumps(result)
                    )
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": serialised,
                    })
                messages.append({"role": "user", "content": tool_results})

            elif response.stop_reason == "end_turn":
                if self._validation_failed:
                    raise ValueError(
                        f"validation_failed: {' '.join(b.text for b in response.content if hasattr(b, 'text'))}"
                    )
                if self._brief is None:
                    raise ValueError("Agent ended without generating a brief.")
                return self._brief
