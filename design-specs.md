# xp-agent — Experiment Lifecycle Multi-Agent System

**Date:** 2026-05-24
**Author:** Mahesh Gollapalli
**Status:** Approved for implementation

---

## 1. Goal

Build a modular, multi-agent system that automates the full A/B experiment lifecycle — from hypothesis to learning synthesis. Each agent is independently deployable and ships as a standalone portfolio module. Together they form a production-grade experimentation platform demonstrating domain expertise (experimentation, causal inference) + agentic AI engineering (tool use, structured handoffs, multi-agent orchestration).

---

## 2. Architecture

```
Hypothesis (free text)
    ↓
[Design Agent]         → experiments/{id}/brief.json
    ↓
[Health Monitor Agent] → experiments/{id}/health_reports/{date}.json  (daily during run)
    ↓
[Analysis Agent]       → experiments/{id}/analysis_report.json
    ↓
[Decision Agent]       → experiments/{id}/decision.json
    ↓
[Learning Synthesiser] → experiments/{id}/learning_card.md
                       → knowledge_base/{tag}.md
```

Each agent:

- Accepts structured JSON input (Pydantic schema)
- Calls deterministic Python tool functions
- Uses Claude as the reasoning/narrative layer
- Emits structured JSON output consumed by the next agent
- Runs standalone via CLI or as part of the full pipeline

**Entry point:**

```bash
python -m xpagent design "showing social proof on checkout will increase broadband upsell conversion"
python -m xpagent analyze --exp-id exp_001 --data results.csv
python -m xpagent decide --exp-id exp_001
python -m xpagent health --exp-id exp_001 --data daily_snapshot.csv
python -m xpagent synthesise --exp-id exp_001
python -m xpagent run --exp-id exp_001  # full pipeline
```

---

## 3. Tech Stack

| Layer             | Choice                                             |
| ----------------- | -------------------------------------------------- |
| Language          | Python 3.11+                                       |
| Agent SDK         | Anthropic Python SDK (tool use)                    |
| Schema validation | Pydantic v2                                        |
| Data storage      | SQLite (local), BigQuery adapter (optional)        |
| CLI               | argparse or Typer                                  |
| Tests             | pytest, fixtures for known-answer cases            |
| Demo data         | Synthetic Sky-like telco dataset (ships with repo) |

---

## 4. Agent Specifications

### 4.1 Design Agent (v0.1)

**Input:** free-text hypothesis string

**Tools:**

- `validate_hypothesis(text: str) -> ValidationResult` — scores against SMART criteria, returns gaps
- `suggest_metrics(hypothesis: str) -> MetricSuggestion` — primary metric, guardrail metrics
- `calculate_sample_size(baseline_rate, mde, power, alpha) -> int` — per-variant n
- `estimate_runtime(sample_size, daily_traffic) -> int` — days to significance
- `generate_brief(inputs) -> ExperimentBrief` — assembles structured brief

**Output:** `experiments/{id}/brief.json`

```json
{
  "exp_id": "exp_001",
  "hypothesis": "...",
  "primary_metric": "checkout_conversion_rate",
  "guardrail_metrics": ["arpu", "return_rate"],
  "mde": 0.05,
  "sample_size_per_variant": 12400,
  "estimated_runtime_days": 14,
  "traffic_split": "50/50",
  "risks": ["novelty effect likely — monitor week 1 separately"],
  "created_at": "2026-05-24T10:00:00Z"
}
```

**Failure modes:**

- Hypothesis too vague → `validation_failed` with specific gap
- No measurable metric identifiable → prompt user to clarify before proceeding

---

### 4.2 Health Monitor Agent (v0.4)

**Input:** `brief.json` + daily data snapshot (CSV or BigQuery query)

**Tools:**

- `check_srm(control_n, treatment_n, expected_split) -> SRMResult` — chi-square test on traffic split
- `monitor_guardrails(daily_metrics, thresholds) -> GuardrailStatus` — red/amber/green per metric
- `detect_novelty_effect(week1_data, week2_data) -> NoveltyResult` — flags inflated early lift
- `sequential_test(cumulative_data, alpha_spending) -> StoppingDecision` — safe early stop using alpha spending (Pocock/O'Brien-Fleming), not naive peeking

**Output:** `experiments/{id}/health_reports/{date}.json`

```json
{
  "date": "2026-05-25",
  "overall_status": "AMBER",
  "srm": { "status": "OK", "p_value": 0.43 },
  "guardrails": { "arpu": "GREEN", "return_rate": "AMBER" },
  "novelty_effect": { "detected": false },
  "early_stop": { "recommended": false, "reason": "insufficient power" },
  "actions": ["Monitor return_rate daily — trending -2% vs baseline"]
}
```

**Failure modes:**

- SRM detected → pipeline status set to `PAUSED`, outputs explanation, stops further analysis until resolved

---

### 4.3 Analysis Agent (v0.2)

**Input:** `brief.json` + final results data

**Tools:**

- `check_srm(control_n, treatment_n, expected_split) -> SRMResult` — final check before analysis
- `frequentist_test(control, treatment, metric_type) -> FrequentistResult` — t-test/z-test, p-value, 95% CI
- `bayesian_analysis(control, treatment) -> BayesianResult` — P(treatment > control), expected loss
- `cuped_adjustment(data, covariate) -> AdjustedData` — variance reduction using pre-experiment covariate
- `segment_breakdown(data, dimensions) -> SegmentResults` — cuts by device, geo, customer segment
- `effect_size(delta, pooled_std) -> float` — Cohen's d

**Output:** `experiments/{id}/analysis_report.json` — full stat breakdown + LLM-generated narrative

**Failure modes:**

- SRM present in final data → outputs `INVALID` status, no statistical conclusions drawn
- Underpowered result → outputs `INCONCLUSIVE` with recommended extension duration

---

### 4.4 Decision Agent (v0.3)

**Input:** `analysis_report.json` + business context (revenue per conversion, rollout cost, strategic priority)

**Tools:**

- `calculate_business_impact(effect_size, annual_traffic, revenue_per_conversion) -> BusinessImpact` — £ uplift
- `assess_guardrail_breach(guardrail_results, thresholds) -> BreachAssessment` — hard stop if breach
- `sensitivity_check(effect_size, decay_scenarios) -> SensitivityResult` — what if effect decays 20-50%?

**Output:** `experiments/{id}/decision.json`

```json
{
  "recommendation": "SHIP",
  "confidence": "high",
  "reasoning": "Primary metric significant at p=0.02 (frequentist) and 94% P(win) (Bayesian). Guardrails clean. £1.2M estimated annual uplift at 30% decay scenario.",
  "estimated_annual_impact_gbp": 1200000,
  "caveats": [
    "monitor ARPU for 4 weeks post-launch",
    "novelty effect not fully resolved"
  ],
  "alternative": "10% holdout for 8 weeks to validate long-term retention"
}
```

**Failure modes:**

- Any guardrail breach → recommendation forced to `DO_NOT_SHIP` regardless of primary metric result
- Inconclusive analysis input → recommendation is `EXTEND`, not a ship/kill call

---

### 4.5 Learning Synthesiser (v0.5)

**Input:** all outputs from agents 1-4 for a completed experiment

**Tools:**

- `extract_learnings(brief, analysis, decision) -> LearningCard` — structured insight extraction
- `tag_learnings(learnings) -> list[str]` — auto-tags: surface, metric_type, segment, outcome
- `update_knowledge_base(learning_card, tags) -> None` — appends to `knowledge_base/{tag}.md`
- `find_related(tags) -> list[str]` — surfaces past experiments with overlapping tags

**Output:**

- `experiments/{id}/learning_card.md` — human-readable learning record
- `knowledge_base/{tag}.md` — updated knowledge base entries

Over time: knowledge base is queryable — "what do we know about social proof on checkout?" surfaces relevant past learning cards.

---

## 5. Data Layer

**File structure:**

```
xp-agent/
  experiments/
    {exp_id}/
      brief.json
      health_reports/
        {date}.json
      analysis_report.json
      decision.json
      learning_card.md
  knowledge_base/
    social_proof.md
    checkout.md
    ...
  data/
    synthetic/
      exp_001_results.csv      # clear winner
      exp_002_results.csv      # SRM present
      exp_003_results.csv      # guardrail breach
      exp_004_results.csv      # inconclusive / underpowered
      exp_005_results.csv      # novelty effect
```

**Backends:**

- `LocalBackend` (SQLite + file system) — default, zero config
- `BigQueryBackend` — optional, same interface, swap via config

---

## 6. Error Handling

| Failure                       | Behaviour                                                        |
| ----------------------------- | ---------------------------------------------------------------- |
| Hypothesis too vague          | Design Agent returns `validation_failed` with specific gap       |
| SRM detected (health check)   | Pipeline status → `PAUSED`, stops analysis until resolved        |
| SRM detected (final analysis) | Analysis marked `INVALID`, no stat conclusions                   |
| Underpowered result           | Analysis returns `INCONCLUSIVE`, Decision Agent outputs `EXTEND` |
| Guardrail breach              | Decision Agent forces `DO_NOT_SHIP` regardless of primary metric |
| Any unexpected tool error     | Fail loud with full traceback — no silent swallowing             |

---

## 7. Testing Strategy

**Unit tests (no LLM calls):**

- All tool functions tested with known-answer fixtures
- Design Agent: 5 hypotheses (2 valid, 2 vague, 1 unmeasurable)
- Analysis Agent: 4 datasets (winner, SRM, inconclusive, guardrail breach)
- Decision Agent: guardrail breach must always produce `DO_NOT_SHIP`

**Integration tests (real Claude calls, gated behind `--integration` flag):**

- Full pipeline run on synthetic exp_001 dataset
- Expected output shapes validated against Pydantic schemas

---

## 8. Portfolio Release Plan

| Tag  | Milestone                     | What ships                                           |
| ---- | ----------------------------- | ---------------------------------------------------- |
| v0.1 | Design Agent complete         | CLI + hypothesis → brief, synthetic demo             |
| v0.2 | Analysis Agent complete       | Full stat analysis on synthetic data                 |
| v0.3 | Decision Agent complete       | Ship/kill/extend recommendation with business impact |
| v0.4 | Health Monitor Agent complete | Daily monitoring + SRM + sequential testing          |
| v0.5 | Learning Synthesiser complete | Knowledge base, cross-experiment retrieval           |
| v1.0 | Full orchestrated pipeline    | Polish, README, demo video, blog post                |

---

## 9. Out of Scope

- UI / web dashboard (CLI only for v1.0)
- Real-time streaming data ingestion
- Multi-variate (MVT) experiments — A/B only for v1.0
- Automated experiment scheduling / traffic allocation
- Integration with third-party tools (Optimizely, Adobe Target) — v2 consideration
