from __future__ import annotations
import typer
from xpagent.agents.design import DesignAgent
from xpagent.storage import LocalBackend

app = typer.Typer(help="xp-agent: A/B experiment lifecycle CLI")


@app.callback()
def callback():
    """xp-agent: A/B experiment lifecycle CLI"""


@app.command()
def design(hypothesis: str = typer.Argument(..., help="Free-text experiment hypothesis")):
    """Design an A/B experiment from a hypothesis."""
    agent = DesignAgent()
    backend = LocalBackend()
    try:
        brief = agent.run(hypothesis)
        backend.save_brief(brief)
        typer.echo(f"Brief saved: {brief.exp_id}")
        typer.echo(f"  Primary metric: {brief.primary_metric}")
        typer.echo(f"  Sample size/variant: {brief.sample_size_per_variant:,}")
        typer.echo(f"  Estimated runtime: {brief.estimated_runtime_days} days")
    except ValueError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1)
