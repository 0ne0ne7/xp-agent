from __future__ import annotations
import json
from pathlib import Path
import typer
import pandas as pd

from xpagent.agents.design import DesignAgent
from xpagent.agents.analysis import AnalysisAgent
from xpagent.agents.decision import DecisionAgent
from xpagent.agents.health import HealthAgent
from xpagent.agents.learning import LearningAgent
from xpagent.models.analysis import AnalysisReport
from xpagent.models.decision import DecisionReport
from xpagent.storage import LocalBackend

app = typer.Typer(help="xp-agent: A/B experiment lifecycle CLI")
_backend = LocalBackend()


@app.callback()
def callback():
    """xp-agent: A/B experiment lifecycle CLI"""


@app.command()
def design(hypothesis: str = typer.Argument(..., help="Free-text experiment hypothesis")):
    """Design an A/B experiment from a hypothesis."""
    agent = DesignAgent()
    try:
        brief = agent.run(hypothesis)
        _backend.save_brief(brief)
        typer.echo(f"Brief saved: {brief.exp_id}")
        typer.echo(f"  Primary metric: {brief.primary_metric}")
        typer.echo(f"  Sample size/variant: {brief.sample_size_per_variant:,}")
        typer.echo(f"  Estimated runtime: {brief.estimated_runtime_days} days")
    except ValueError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1)


@app.command()
def analyze(
    exp_id: str = typer.Option(..., "--exp-id"),
    data: Path = typer.Option(..., "--data", exists=True),
):
    """Run statistical analysis on experiment results."""
    brief = _backend.load_brief(exp_id)
    df = pd.read_csv(data)
    agent = AnalysisAgent()
    report = agent.run(brief, df)
    _backend.save_json(exp_id, "analysis_report.json", report.model_dump(mode="json"))
    typer.echo(f"Analysis complete: {report.status}")
    if report.frequentist:
        typer.echo(f"  p-value: {report.frequentist.p_value:.4f}")
        typer.echo(f"  Relative lift: {report.frequentist.relative_lift:.2%}")


@app.command()
def decide(
    exp_id: str = typer.Option(..., "--exp-id"),
    annual_traffic: int = typer.Option(500_000),
    revenue_per_conversion: float = typer.Option(240.0),
):
    """Generate ship/kill/extend recommendation."""
    analysis_data = _backend.load_json(exp_id, "analysis_report.json")
    analysis = AnalysisReport(**analysis_data)
    agent = DecisionAgent()
    report = agent.run(analysis, {"annual_traffic": annual_traffic, "revenue_per_conversion": revenue_per_conversion})
    _backend.save_json(exp_id, "decision.json", report.model_dump(mode="json"))
    typer.echo(f"Decision: {report.recommendation}")
    typer.echo(f"  Confidence: {report.confidence}")
    if report.estimated_annual_impact_gbp:
        typer.echo(f"  Estimated annual impact: £{report.estimated_annual_impact_gbp:,.0f}")


@app.command()
def health(
    exp_id: str = typer.Option(..., "--exp-id"),
    data: Path = typer.Option(..., "--data", exists=True),
):
    """Run daily health check on a running experiment."""
    brief = _backend.load_brief(exp_id)
    df = pd.read_csv(data)
    agent = HealthAgent()
    report = agent.run(brief, df)
    from datetime import date
    filename = f"health_reports/{date.today().isoformat()}.json"
    _backend.save_json(exp_id, filename, report.model_dump(mode="json"))
    typer.echo(f"Health status: {report.overall_status}")
    for action in report.actions:
        typer.echo(f"  - {action}")


@app.command()
def synthesise(exp_id: str = typer.Option(..., "--exp-id")):
    """Synthesise learnings from a completed experiment."""
    brief = _backend.load_brief(exp_id)
    analysis_data = _backend.load_json(exp_id, "analysis_report.json")
    decision_data = _backend.load_json(exp_id, "decision.json")
    analysis = AnalysisReport(**analysis_data)
    decision = DecisionReport(**decision_data)
    agent = LearningAgent()
    card = agent.run(brief, analysis, decision)
    card_path = Path("experiments") / exp_id / "learning_card.md"
    card_path.parent.mkdir(parents=True, exist_ok=True)
    card_path.write_text(json.dumps(card.model_dump(mode="json"), indent=2))
    typer.echo(f"Learning card saved: {card_path}")
    typer.echo(f"  Outcome: {card.outcome}")
    typer.echo(f"  Tags: {', '.join(card.tags)}")


@app.command(name="run")
def run_pipeline(
    exp_id: str = typer.Option(..., "--exp-id"),
    data: Path = typer.Option(..., "--data", exists=True),
):
    """Run full pipeline: analysis → decision → learning synthesis."""
    typer.echo(f"Running full pipeline for {exp_id}...")
    brief = _backend.load_brief(exp_id)
    df = pd.read_csv(data)

    typer.echo("Step 1/3: Analysis")
    analysis = AnalysisAgent().run(brief, df)
    _backend.save_json(exp_id, "analysis_report.json", analysis.model_dump(mode="json"))
    typer.echo(f"  Status: {analysis.status}")

    typer.echo("Step 2/3: Decision")
    decision = DecisionAgent().run(analysis)
    _backend.save_json(exp_id, "decision.json", decision.model_dump(mode="json"))
    typer.echo(f"  Recommendation: {decision.recommendation}")

    typer.echo("Step 3/3: Learning synthesis")
    card = LearningAgent().run(brief, analysis, decision)
    card_path = Path("experiments") / exp_id / "learning_card.md"
    card_path.parent.mkdir(parents=True, exist_ok=True)
    card_path.write_text(json.dumps(card.model_dump(mode="json"), indent=2))
    typer.echo(f"  Learning card: {card_path}")

    typer.echo(f"\nPipeline complete. Recommendation: {decision.recommendation}")
