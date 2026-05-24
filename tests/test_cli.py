from typer.testing import CliRunner
from unittest.mock import patch, MagicMock
from xpagent.cli import app
from xpagent.models.brief import ExperimentBrief
from datetime import datetime, timezone

runner = CliRunner()


def _mock_brief():
    return ExperimentBrief(
        exp_id="exp_abc123",
        hypothesis="test",
        primary_metric="checkout_conversion_rate",
        guardrail_metrics=["arpu"],
        mde=0.05,
        sample_size_per_variant=10000,
        estimated_runtime_days=14,
    )


def test_design_command_success():
    mock_brief = _mock_brief()
    with patch("xpagent.cli.DesignAgent") as MockAgent, \
         patch("xpagent.cli.LocalBackend") as MockBackend:
        MockAgent.return_value.run.return_value = mock_brief
        MockBackend.return_value.save_brief.return_value = None

        result = runner.invoke(app, ["design", "social proof increases conversion"])

    assert result.exit_code == 0
    assert "exp_abc123" in result.output


def test_design_command_validation_failure():
    with patch("xpagent.cli.DesignAgent") as MockAgent:
        MockAgent.return_value.run.side_effect = ValueError("validation_failed: not specific")
        result = runner.invoke(app, ["design", "make things better"])

    assert result.exit_code == 1
    assert "validation_failed" in result.output
