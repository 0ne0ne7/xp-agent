Show the current state of an experiment — all output files that exist so far.

Usage: /check-experiment <exp_id>

```bash
cd /Users/mahesh/Projects/learning/xp-agent
EXP_DIR="experiments/$ARGUMENTS"
echo "=== brief.json ===" && cat "$EXP_DIR/brief.json" 2>/dev/null || echo "(not yet created)"
echo "=== analysis_report.json ===" && cat "$EXP_DIR/analysis_report.json" 2>/dev/null || echo "(not yet created)"
echo "=== decision.json ===" && cat "$EXP_DIR/decision.json" 2>/dev/null || echo "(not yet created)"
echo "=== learning_card.md ===" && cat "$EXP_DIR/learning_card.md" 2>/dev/null || echo "(not yet created)"
echo "=== health reports ===" && ls "$EXP_DIR/health_reports/" 2>/dev/null || echo "(none)"
```

Summarise what stage the experiment is at and what the next step should be.
