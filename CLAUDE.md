# xp-agent — Claude Code Guide

## Package Manager

Use `uv` for everything. Never use `pip` or `python` directly.

```bash
uv sync                          # install / refresh deps
uv run pytest tests/ -v          # run tests
uv run python -m xpagent --help  # CLI
```

## Test Commands

```bash
# Full unit suite (no API key needed) — 45 tests
uv run pytest tests/ -v

# Single module
uv run pytest tests/tools/test_design.py -v

# One test
uv run pytest tests/tools/test_health.py::test_check_srm_detects_imbalance -v

# Integration (needs ANTHROPIC_API_KEY)
uv run pytest tests/ -v -m integration
```

**All 45 unit tests must pass before committing anything.**

## Architecture in One Sentence Per Layer

- **`xpagent/models/`** — Pydantic v2 schemas. Every agent input/output is typed here.
- **`xpagent/tools/`** — Pure Python functions. No Claude, no side effects. Fully unit-testable.
- **`xpagent/agents/`** — Claude tool-use loops. Each wraps a set of tools with a system prompt.
- **`xpagent/storage.py`** — `LocalBackend`: reads/writes `experiments/{id}/*.json`.
- **`xpagent/cli.py`** — Typer CLI. Thin wrappers: load → run agent → save → echo result.

## Adding a New Tool Function

1. Add function to `xpagent/tools/<module>.py`
2. Add test to `tests/tools/test_<module>.py` — use known-answer fixture
3. Run `uv run pytest tests/tools/test_<module>.py -v` — must pass
4. Register the tool in the relevant agent's `_TOOLS` list and `_dispatch()` method

## Adding a New Agent

1. Create `xpagent/agents/<name>.py` — copy the tool-use loop from `design.py`
2. Define `_TOOLS`, `_SYSTEM`, and a `run()` method returning a Pydantic model
3. Add a CLI command in `xpagent/cli.py`
4. Write a mocked unit test in `tests/agents/test_<name>_agent.py`

## Key Invariants (never break these)

- Guardrail breach (`severity == "MAJOR"`) → `recommendation = DO_NOT_SHIP` always
- SRM detected → `AnalysisReport.status = "INVALID"` → no stat conclusions
- `INCONCLUSIVE` analysis → `recommendation = EXTEND`
- Tools are pure functions — no Claude calls inside tool files

## Synthetic Data

```
data/synthetic/exp_001_results.csv  → clear winner → SHIP
data/synthetic/exp_002_results.csv  → SRM          → INVALID / DO_NOT_SHIP
data/synthetic/exp_003_results.csv  → ARPU breach  → DO_NOT_SHIP
data/synthetic/exp_004_results.csv  → underpowered → INCONCLUSIVE / EXTEND
data/synthetic/exp_005_results.csv  → novelty      → novelty flagged
```

Columns: `user_id, variant, converted, arpu, pre_exp_arpu, device, week`

## File Storage Layout

```
experiments/
  {exp_id}/
    brief.json
    analysis_report.json
    decision.json
    health_reports/{date}.json
    learning_card.md
knowledge_base/
  {tag}.md
```

## Environment

Needs `ANTHROPIC_API_KEY` only for real Claude calls. Unit tests mock the client — no key needed.
