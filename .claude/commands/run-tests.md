Run the full xp-agent unit test suite (no Claude API key required).

```bash
cd /Users/mahesh/Projects/learning/xp-agent && uv run pytest tests/ -v -m "not integration"
```

Expected: 45 passed. If any fail, show the traceback and identify which layer broke (models / tools / agents / cli / storage).
