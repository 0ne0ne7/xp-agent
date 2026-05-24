import json
import pytest
from unittest.mock import MagicMock, patch
from xpagent.agents.design import DesignAgent
from xpagent.models.brief import ExperimentBrief


def make_tool_use_block(name, input_data, block_id="tu_001"):
    block = MagicMock()
    block.type = "tool_use"
    block.id = block_id
    block.name = name
    block.input = input_data
    return block


def make_text_block(text):
    block = MagicMock()
    block.type = "text"
    block.text = text
    return block


def test_design_agent_returns_brief():
    """Agent calls tools and returns ExperimentBrief without real Claude."""
    agent = DesignAgent()

    # Simulate: Claude calls generate_brief in first turn, then stops
    tool_block = make_tool_use_block("generate_brief", {
        "hypothesis": "Social proof increases conversion",
        "primary_metric": "checkout_conversion_rate",
        "guardrail_metrics": ["arpu", "return_rate"],
        "mde": 0.05,
        "baseline_rate": 0.05,
        "daily_traffic": 10000,
    })

    final_response = MagicMock()
    final_response.stop_reason = "end_turn"
    final_response.content = [make_text_block("Experiment brief generated.")]

    tool_response = MagicMock()
    tool_response.stop_reason = "tool_use"
    tool_response.content = [tool_block]

    with patch.object(agent.client.messages, "create", side_effect=[tool_response, final_response]):
        brief = agent.run("Social proof increases conversion")

    assert isinstance(brief, ExperimentBrief)
    assert brief.primary_metric == "checkout_conversion_rate"


def test_design_agent_raises_on_validation_failure():
    agent = DesignAgent()

    validate_block = make_tool_use_block("validate_hypothesis", {"text": "make things better"})

    stop_response = MagicMock()
    stop_response.stop_reason = "end_turn"
    stop_response.content = [make_text_block("Hypothesis is too vague. Gaps: not specific, not measurable.")]

    tool_response = MagicMock()
    tool_response.stop_reason = "tool_use"
    tool_response.content = [validate_block]

    with patch.object(agent.client.messages, "create", side_effect=[tool_response, stop_response]):
        with pytest.raises(ValueError, match="validation_failed"):
            agent.run("make things better")
