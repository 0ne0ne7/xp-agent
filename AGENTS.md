# xp-agent — Agent Guide

Multi-agent A/B experiment lifecycle system. Five Claude-powered agents chain from hypothesis to learning synthesis.

## Environment

- **Python**: 3.11+ (repo uses 3.13)
- **Package manager**: `uv` — always prefix commands with `uv run`
- **Install deps**: `uv sync`
- **Entry point**: `uv run python -m xpagent <command>`

## Repository Layout

```
xp-agent/
  xpagent/
    models/       # Pydantic v2 schemas (shared data contracts)
    tools/        # Pure Python statistical functions (no Claude)
    agents/       # Claude tool-use agents (one per lifecycle stage)
    cli.py        # Typer CLI (6 commands)
    storage.py    # LocalBackend — file I/O under experiments/{id}/
  tests/
    tools/        # Unit tests for all tool functions (no Claude calls)
    agents/       # Unit tests for agents (Claude mocked)
    test_cli.py
    test_models.py
    test_storage.py
  data/
    synthetic/    # 5 CSV datasets for testing each failure mode
  experiments/    # Created at runtime — one dir per exp_id
  knowledge_base/ # Created at runtime — markdown files by tag
```

## Running Tests

```bash
# All unit tests (no Claude API needed)
uv run pytest tests/ -v

# Single file
uv run pytest tests/tools/test_design.py -v

# Specific test
uv run pytest tests/tools/test_health.py::test_check_srm_detects_imbalance -v

# Exclude integration (same as default — no integration tests exist yet)
uv run pytest tests/ -v -m "not integration"
```

Expected result: **45 passed**.

Test files and what they cover:

| File | Tests | Needs Claude? |
|---|---|---|
| `tests/test_models.py` | Pydantic model round-trips, JSON serialization | No |
| `tests/test_storage.py` | LocalBackend save/load, nested dirs | No |
| `tests/tools/test_design.py` | validate_hypothesis, suggest_metrics, sample size, runtime, generate_brief | No |
| `tests/tools/test_health.py` | check_srm, monitor_guardrails, detect_novelty_effect, sequential_test | No |
| `tests/tools/test_analysis.py` | frequentist_test, bayesian_analysis, cuped_adjustment, effect_size, segment_breakdown | No |
| `tests/tools/test_decision.py` | calculate_business_impact, assess_guardrail_breach, sensitivity_check | No |
| `tests/tools/test_learning.py` | extract_learnings, tag_learnings, update_knowledge_base, find_related | No |
| `tests/agents/test_design_agent.py` | DesignAgent tool-use loop, validation failure path | No (Claude mocked) |
| `tests/test_cli.py` | design command success + validation failure | No (Claude mocked) |

## Architecture

```
Hypothesis (free text)
    ↓
[DesignAgent]      → experiments/{id}/brief.json
    ↓
[HealthAgent]      → experiments/{id}/health_reports/{date}.json
    ↓
[AnalysisAgent]    → experiments/{id}/analysis_report.json
    ↓
[DecisionAgent]    → experiments/{id}/decision.json
    ↓
[LearningAgent]    → experiments/{id}/learning_card.md
                   → knowledge_base/{tag}.md
```

### Agent Pattern (all agents identical structure)

```python
while True:
    response = client.messages.create(model=..., tools=_TOOLS, messages=messages)
    if response.stop_reason == "tool_use":
        # dispatch each tool_use block to Python function
        # append tool_result blocks to messages
    elif response.stop_reason == "end_turn":
        # extract result and return
```

Tools are deterministic Python functions in `xpagent/tools/`. Claude decides which to call and in what order; Python executes them.

## CLI Commands

```bash
# Requires ANTHROPIC_API_KEY
uv run python -m xpagent design "Showing social proof on checkout will increase conversion by 5%"
uv run python -m xpagent health   --exp-id <id> --data data/synthetic/exp_001_results.csv
uv run python -m xpagent analyze  --exp-id <id> --data data/synthetic/exp_001_results.csv
uv run python -m xpagent decide   --exp-id <id>
uv run python -m xpagent synthesise --exp-id <id>
uv run python -m xpagent run      --exp-id <id> --data data/synthetic/exp_001_results.csv
```

`run` = analyze → decide → synthesise in one shot.

## Synthetic Datasets

| File | Scenario | Expected behaviour |
|---|---|---|
| `exp_001_results.csv` | Clear winner (+5% conversion, clean guardrails) | VALID → SHIP |
| `exp_002_results.csv` | SRM — treatment got 30% more traffic | INVALID → DO_NOT_SHIP |
| `exp_003_results.csv` | Guardrail breach — ARPU drops ~£4 | VALID but DO_NOT_SHIP |
| `exp_004_results.csv` | Underpowered (n=800/variant) | INCONCLUSIVE → EXTEND |
| `exp_005_results.csv` | Novelty effect — week1 inflated | Status varies; novelty flagged |

Columns: `user_id, variant, converted, arpu, pre_exp_arpu, device, week`

## Key Invariants

- Guardrail breach (`severity == "MAJOR"`) **always** forces `DO_NOT_SHIP` regardless of primary metric.
- SRM detected → `AnalysisReport.status = "INVALID"` → no statistical conclusions.
- `INCONCLUSIVE` analysis → `DecisionReport.recommendation = "EXTEND"`.
- All tool functions are pure Python (no side effects, no Claude calls) — safe to call in tests.

## Adding a New Test

1. Write test in the appropriate `tests/` file.
2. Test a tool function directly — no need to mock Claude.
3. For agent tests, mock `agent.client.messages.create` with `unittest.mock.patch`.
4. Run `uv run pytest tests/ -v` — all 45 + new tests must pass.

## Common Issues

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: xpagent` | Run `uv sync` first |
| `ANTHROPIC_API_KEY not set` | Only needed for real Claude calls; unit tests work without it |
| `experiments/` not found | Created automatically on first `save_brief` call |
| Test imports `anthropic.Anthropic()` fails | Set `ANTHROPIC_API_KEY=dummy` in env — unit tests mock the client |
