Run the full analysis → decision → learning pipeline for an experiment.

Usage: /run-pipeline <exp_id> <dataset>

Dataset options (use relative path from xp-agent/):
- data/synthetic/exp_001_results.csv  (clear winner)
- data/synthetic/exp_002_results.csv  (SRM)
- data/synthetic/exp_003_results.csv  (guardrail breach)
- data/synthetic/exp_004_results.csv  (inconclusive)
- data/synthetic/exp_005_results.csv  (novelty effect)

```bash
cd /Users/mahesh/Projects/learning/xp-agent && uv run python -m xpagent run --exp-id $EXP_ID --data $DATASET
```

After running, show all output files:
```bash
cat experiments/<exp_id>/analysis_report.json
cat experiments/<exp_id>/decision.json
cat experiments/<exp_id>/learning_card.md
```

Summarise: analysis status, recommendation, estimated annual impact, key learnings.
