Design a new A/B experiment from a hypothesis string.

Usage: /design-experiment <hypothesis>

Steps:
1. Run the design command with the provided hypothesis
2. Show the saved brief (exp_id, primary metric, sample size, runtime)
3. Print the full brief.json content

```bash
cd /Users/mahesh/Projects/learning/xp-agent && uv run python -m xpagent design "$ARGUMENTS"
```

After running, find the exp_id in the output and show:
```bash
cat experiments/<exp_id>/brief.json
```

If validation fails, explain the SMART criteria gaps returned and suggest how to strengthen the hypothesis.
