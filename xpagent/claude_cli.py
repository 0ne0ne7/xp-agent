from __future__ import annotations
import subprocess


def call_claude(prompt: str, model: str = "claude-sonnet-4-5") -> str:
    """Call claude CLI subprocess. Returns empty string on failure."""
    result = subprocess.run(
        ["claude", "-p", prompt, "--model", model],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        return ""
    return result.stdout.strip()
