# xp-agent

A modular, multi-agent system that automates the full A/B experiment lifecycle — from hypothesis to learning synthesis. Built with the Anthropic Python SDK (tool use) and Pydantic v2.

Each agent is independently deployable via CLI. Together they form a production-grade experimentation platform demonstrating domain expertise (experimentation, causal inference) and agentic AI engineering (tool use, structured handoffs, multi-agent orchestration).

---

## Architecture

```
Hypothesis (free text)
    ↓
[Design Agent]          → experiments/{id}/brief.json
    ↓
[Health Monitor Agent]  → experiments/{id}/health_reports/{date}.json
    ↓
[Analysis Agent]        → experiments/{id}/analysis_report.json
    ↓
[Decision Agent]        → experiments/{id}/decision.json
    ↓
[Learning Synthesiser]  → experiments/{id}/learning_card.md
                        → knowledge_base/{tag}.md
```

Each agent:
- Accepts structured input (Pydantic schema)
- Calls deterministic Python tool functions for statistical computation
- Uses Claude as the reasoning and narrative layer
- Emits structured JSON consumed by the next agent

---

## Tech Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11+ |
| Agent SDK | Anthropic Python SDK (tool use) |
| Schema validation | Pydantic v2 |
| CLI | Typer |
| Statistics | scipy, numpy, pandas |
| Tests | pytest |
| Package manager | uv |

---

## Quickstart

**Prerequisites:** Python 3.11+, [uv](https://docs.astral.sh/uv/), `ANTHROPIC_API_KEY`

```bash
git clone <repo>
cd xp-agent
uv sync
export ANTHROPIC_API_KEY=sk-ant-...
```

### Run the full pipeline

```bash
# 1. Design an experiment
uv run python -m xpagent design \
  "Showing social proof on checkout will increase broadband upsell conversion rate by 5%"

# Note the exp_id from output, e.g. exp_a1b2c3

# 2. Run full pipeline (analysis → decision → learning)
uv run python -m xpagent run \
  --exp-id exp_a1b2c3 \
  --data data/synthetic/exp_001_results.csv
```

### Run agents individually

```bash
uv run python -m xpagent health    --exp-id exp_a1b2c3 --data data/synthetic/exp_001_results.csv
uv run python -m xpagent analyze   --exp-id exp_a1b2c3 --data data/synthetic/exp_001_results.csv
uv run python -m xpagent decide    --exp-id exp_a1b2c3
uv run python -m xpagent synthesise --exp-id exp_a1b2c3
```

---

## Agents

### Design Agent
Converts a free-text hypothesis into a structured experiment brief.

**Tools:** `validate_hypothesis` (SMART criteria) · `suggest_metrics` · `calculate_sample_size` (two-proportion z-test power analysis) · `estimate_runtime` · `generate_brief`

**Failure modes:** vague hypothesis → `validation_failed` with specific gap

### Health Monitor Agent
Daily health check during a live experiment.

**Tools:** `check_srm` (chi-square) · `monitor_guardrails` (RED/AMBER/GREEN) · `detect_novelty_effect` (week1 vs week2 lift) · `sequential_test` (O'Brien-Fleming boundary)

**Failure modes:** SRM detected → pipeline status `PAUSED`

### Analysis Agent
Statistical analysis on final results data.

**Tools:** `check_srm` · `frequentist_test` (two-proportion z-test, 95% CI) · `bayesian_analysis` (Beta-Binomial Monte Carlo) · `cuped_adjustment` (variance reduction) · `segment_breakdown` · `effect_size` (Cohen's d)

**Failure modes:** SRM → `INVALID` (no conclusions) · underpowered → `INCONCLUSIVE`

### Decision Agent
Translates statistics into a business recommendation.

**Tools:** `calculate_business_impact` (£ uplift) · `assess_guardrail_breach` · `sensitivity_check` (20%/50% decay scenarios)

**Invariant:** guardrail breach always forces `DO_NOT_SHIP` regardless of primary metric significance.

**Output:** `SHIP` / `DO_NOT_SHIP` / `EXTEND`

### Learning Synthesiser
Extracts structured learnings and updates a queryable knowledge base.

**Tools:** `extract_learnings` · `tag_learnings` · `update_knowledge_base` · `find_related`

**Output:** `learning_card.md` + `knowledge_base/{tag}.md` — queryable across experiments.

---

## Synthetic Datasets

Five pre-built datasets ship with the repo to demonstrate each failure mode:

| Dataset | Scenario | Expected outcome |
|---|---|---|
| `exp_001_results.csv` | Clear winner (+5% conversion) | `VALID` → `SHIP` |
| `exp_002_results.csv` | SRM (treatment got 30% more traffic) | `INVALID` → `DO_NOT_SHIP` |
| `exp_003_results.csv` | Guardrail breach (ARPU drops ~£4) | `DO_NOT_SHIP` |
| `exp_004_results.csv` | Underpowered (n=800/variant) | `INCONCLUSIVE` → `EXTEND` |
| `exp_005_results.csv` | Novelty effect (week1 lift inflated) | novelty flagged |

---

## Testing

Unit tests cover all tool functions with known-answer fixtures. No Claude API key required.

```bash
uv run pytest tests/ -v
# 45 passed
```

Agent tests mock the Claude client — also run without an API key.

```bash
uv run pytest tests/agents/ -v
```

---

## Project Structure

```
xp-agent/
  xpagent/
    models/       # Pydantic schemas (shared data contracts)
    tools/        # Pure Python statistical functions (no Claude)
    agents/       # Claude tool-use agents
    cli.py        # Typer CLI
    storage.py    # File-based experiment storage
  tests/
    tools/        # Known-answer unit tests
    agents/       # Mocked agent tests
  data/
    synthetic/    # 5 CSV datasets
  experiments/    # Runtime output (gitignored)
  knowledge_base/ # Runtime knowledge base (gitignored)
```

---

## Release Plan

| Tag | Milestone |
|---|---|
| v0.1 | Design Agent — hypothesis → brief |
| v0.2 | Analysis Agent — full statistical analysis |
| v0.3 | Decision Agent — ship/kill/extend + business impact |
| v0.4 | Health Monitor — daily SRM + guardrails + sequential testing |
| v0.5 | Learning Synthesiser — knowledge base, cross-experiment retrieval |
| v1.0 | Full orchestrated pipeline |
