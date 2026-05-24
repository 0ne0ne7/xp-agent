from __future__ import annotations
import re
from pathlib import Path
from xpagent.models.learning import LearningCard


def tag_learnings(
    surface: str,
    metric_type: str,
    segment: str | None = None,
    outcome: str = "INCONCLUSIVE",
) -> list[str]:
    tags = [surface.lower(), metric_type.lower(), outcome.lower()]
    if segment:
        tags.append(segment.lower())
    return tags


def extract_learnings(
    exp_id: str,
    brief: dict,
    analysis: dict,
    decision: dict,
) -> LearningCard:
    recommendation = decision.get("recommendation", "INCONCLUSIVE")
    outcome = "WON" if recommendation == "SHIP" else ("LOST" if recommendation == "DO_NOT_SHIP" else "INCONCLUSIVE")
    lift = None
    if analysis.get("frequentist"):
        lift = analysis["frequentist"].get("relative_lift")

    return LearningCard(
        exp_id=exp_id,
        title=brief.get("hypothesis", "")[:60],
        hypothesis=brief.get("hypothesis", ""),
        outcome=outcome,
        primary_metric_lift=lift,
        key_learnings=[decision.get("reasoning", "")],
        tags=tag_learnings(
            surface=_extract_surface(brief.get("hypothesis", "")),
            metric_type=brief.get("primary_metric", "unknown"),
            outcome=outcome,
        ),
    )


def _extract_surface(hypothesis: str) -> str:
    surfaces = ["checkout", "homepage", "landing", "cart", "search", "product"]
    h = hypothesis.lower()
    for s in surfaces:
        if s in h:
            return s
    return "unknown"


def update_knowledge_base(card: LearningCard, kb_dir: Path | str | None = None) -> None:
    if kb_dir is None:
        kb_dir = Path(__file__).parent.parent.parent / "knowledge_base"
    kb_dir = Path(kb_dir)
    kb_dir.mkdir(parents=True, exist_ok=True)
    entry = (
        f"\n## {card.exp_id}\n"
        f"**{card.title}**\n"
        f"Outcome: {card.outcome}\n"
        f"Lift: {card.primary_metric_lift}\n"
        + "\n".join(card.key_learnings) + "\n"
    )
    for tag in card.tags:
        tag_file = kb_dir / f"{tag}.md"
        existing = tag_file.read_text() if tag_file.exists() else f"# {tag}\n"
        tag_file.write_text(existing + entry)


def find_related(tags: list[str], kb_dir: Path | str | None = None) -> list[str]:
    if kb_dir is None:
        kb_dir = Path(__file__).parent.parent.parent / "knowledge_base"
    kb_dir = Path(kb_dir)
    exp_ids = []
    for tag in tags:
        tag_file = kb_dir / f"{tag}.md"
        if tag_file.exists():
            found = re.findall(r"## (exp_\w+)", tag_file.read_text())
            exp_ids.extend(found)
    return list(dict.fromkeys(exp_ids))
