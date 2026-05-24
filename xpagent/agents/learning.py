from __future__ import annotations
from xpagent.claude_cli import call_claude
from xpagent.models.analysis import AnalysisReport
from xpagent.models.brief import ExperimentBrief
from xpagent.models.decision import DecisionReport
from xpagent.models.learning import LearningCard
from xpagent.tools.learning import (
    extract_learnings, update_knowledge_base, find_related
)


class LearningAgent:
    def run(self, brief: ExperimentBrief, analysis: AnalysisReport, decision: DecisionReport) -> LearningCard:
        card = extract_learnings(
            exp_id=brief.exp_id,
            brief=brief.model_dump(mode="json"),
            analysis=analysis.model_dump(mode="json"),
            decision=decision.model_dump(mode="json"),
        )

        related = find_related(card.tags)

        lift_str = f"{card.primary_metric_lift:.2%}" if card.primary_metric_lift else "N/A"
        narrative = call_claude(
            f"Write 2-3 sentences summarising what this experiment taught us and what to test next.\n"
            f"Hypothesis: {brief.hypothesis}\n"
            f"Outcome: {card.outcome}\n"
            f"Lift: {lift_str}\n"
            f"Decision: {decision.recommendation.value}\n"
            f"Related past experiments: {related or 'none'}"
        )
        card.key_learnings.append(narrative)
        card.related_experiments = related

        update_knowledge_base(card)
        return card
