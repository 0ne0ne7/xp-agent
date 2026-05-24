import typer
from typing import Optional

app = typer.Typer(help="xp-agent: A/B experiment lifecycle CLI")


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context, version: bool = typer.Option(False, help="Show version")) -> None:
    """xp-agent: A/B experiment lifecycle CLI"""
    if version:
        typer.echo("xpagent 0.1.0")
    elif ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
