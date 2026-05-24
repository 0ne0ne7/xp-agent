from __future__ import annotations
import json
import anthropic
from xpagent.models.analysis import AnalysisReport
from xpagent.models.brief import ExperimentBrief
from xpagent.models.decision import DecisionReport
from xpagent.models.learning import LearningCard
from xpagent.tools.learning import extract_learnings, tag_learnings, update_knowledge_base, find_related

_TOOLS = [
    {
        "name": "extract_learnings",
        "description": "Extract structured learning card from experiment outputs.",
        "input_schema": {
            "type": "object",
            "properties": {
                "exp_id": {"type": "string"},
                "brief": {"type": "object"},
                "analysis": {"type": "object"},
                "decision": {"type": "object"},
            },
            "required": ["exp_id", "brief", "analysis", "decision"],
        },
    },
    {
        "name": "tag_learnings",
        "description": "Auto-tag learning by surface, metric type, segment, outcome.",
        "input_schema": {
            "type": "object",
            "properties": {
                "surface": {"type": "string"},
                "metric_type": {"type": "string"},
                "segment": {"type": "string"},
                "outcome": {"type": "string"},
            },
            "required": ["surface", "metric_type", "outcome"],
        },
    },
    {
        "name": "find_related",
        "description": "Find past experiments with overlapping tags.",
        "input_schema": {
            "type": "object",
            "properties": {"tags": {"type": "array", "items": {"type": "string"}}},
            "required": ["tags"],
        },
    },
]

_SYSTEM = """You are an experiment learning synthesiser.
Given all outputs from a completed experiment:
1. Call extract_learnings to build a structured learning card.
2. Call tag_learnings to categorise it.
3. Call find_related to surface past experiments with overlapping tags.
4. Write a concise narrative summarising what we learned and what to test next."""


class LearningAgent:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.model = "claude-sonnet-4-6"
        self._card: LearningCard | None = None

    def _dispatch(self, name: str, args: dict):
        if name == "extract_learnings":
            return extract_learnings(**args)
        if name == "tag_learnings":
            return tag_learnings(**args)
        if name == "find_related":
            return find_related(args["tags"])
        raise ValueError(f"Unknown tool: {name}")

    def run(self, brief: ExperimentBrief, analysis: AnalysisReport, decision: DecisionReport) -> LearningCard:
        self._card = None
        summary = (
            f"Experiment: {brief.exp_id}\n"
            f"Hypothesis: {brief.hypothesis}\n"
            f"Analysis status: {analysis.status}\n"
            f"Decision: {decision.recommendation}\n"
            f"Reasoning: {decision.reasoning}\n"
        )
        messages = [{"role": "user", "content": summary}]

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
                    if block.name == "extract_learnings":
                        self._card = result
                    serialised = (
                        result.model_dump_json() if hasattr(result, "model_dump_json")
                        else json.dumps(result)
                    )
                    tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": serialised})
                messages.append({"role": "user", "content": tool_results})
            elif response.stop_reason == "end_turn":
                if self._card is None:
                    raise ValueError("LearningAgent did not extract a learning card.")
                narrative = " ".join(b.text for b in response.content if hasattr(b, "text"))
                self._card.key_learnings.append(narrative)
                update_knowledge_base(self._card)
                return self._card
