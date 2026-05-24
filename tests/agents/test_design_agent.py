import json
import pytest
from unittest.mock import patch
from xpagent.agents.design import DesignAgent
from xpagent.models.brief import ExperimentBrief


def test_design_agent_returns_brief():
    with patch("xpagent.agents.design.call_claude", return_value='["novelty effect likely"]'):
        agent = DesignAgent()
        brief = agent.run(
            "Showing social proof on checkout will increase broadband upsell conversion rate by 5%"
        )
    assert isinstance(brief, ExperimentBrief)
    assert brief.primary_metric == "checkout_conversion_rate"
    assert brief.sample_size_per_variant > 0


def test_design_agent_raises_on_validation_failure():
    agent = DesignAgent()
    with pytest.raises(ValueError, match="validation_failed"):
        agent.run("make things better")
