import re
import pytest
from pathlib import Path
from xpagent.tools.learning import extract_learnings, tag_learnings, update_knowledge_base, find_related


def test_tag_learnings_checkout():
    tags = tag_learnings(
        surface="checkout",
        metric_type="conversion",
        segment="mobile",
        outcome="WON",
    )
    assert "checkout" in tags
    assert "conversion" in tags
    assert "mobile" in tags
    assert "won" in tags


def test_extract_learnings():
    brief = {"hypothesis": "social proof on checkout increases conversion", "primary_metric": "conversion_rate"}
    analysis = {"frequentist": {"relative_lift": 0.05, "p_value": 0.02}, "status": "VALID"}
    decision = {"recommendation": "SHIP", "reasoning": "Significant result."}
    card = extract_learnings(exp_id="exp_001", brief=brief, analysis=analysis, decision=decision)
    assert card.exp_id == "exp_001"
    assert card.outcome == "WON"
    assert abs(card.primary_metric_lift - 0.05) < 0.001


def test_update_knowledge_base(tmp_path):
    from xpagent.models.learning import LearningCard
    card = LearningCard(
        exp_id="exp_001",
        title="Social proof test",
        hypothesis="social proof increases conversion",
        outcome="WON",
        primary_metric_lift=0.05,
        key_learnings=["Social proof works on checkout"],
        tags=["checkout", "conversion"],
    )
    update_knowledge_base(card, kb_dir=tmp_path)
    assert (tmp_path / "checkout.md").exists()
    assert (tmp_path / "conversion.md").exists()
    content = (tmp_path / "checkout.md").read_text()
    assert "exp_001" in content


def test_find_related(tmp_path):
    (tmp_path / "checkout.md").write_text("## exp_001\nSome learning\n")
    (tmp_path / "conversion.md").write_text("## exp_002\nAnother\n")
    related = find_related(tags=["checkout"], kb_dir=tmp_path)
    assert "exp_001" in related
