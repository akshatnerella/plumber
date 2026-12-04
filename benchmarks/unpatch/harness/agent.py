"""Headless Claude Code, one call per agent run."""

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AgentResult:
    ok: bool
    cost_usd: float
    duration_s: float
    exit_code: int
    output: str


def run_claude(prompt: str, cwd: Path, model: str, budget_usd: float,
               plugin_dir: Path | None = None, timeout_s: int = 1800) -> AgentResult:
    # plumber: --safe-mode, not --bare — --bare only accepts ANTHROPIC_API_KEY auth. Safe mode still
    # strips every user customization (CLAUDE.md, installed plugins, hooks, memory) so the agent is plain.
    cmd = [os.environ.get("CLAUDE_BIN", "claude"), "-p", prompt, "--safe-mode", "--strict-mcp-config",
           "--output-format", "json",
           "--model", model, "--max-budget-usd", str(budget_usd),
           "--permission-mode", "bypassPermissions", "--no-session-persistence"]
    if plugin_dir is not None:
        cmd += ["--plugin-dir", str(plugin_dir)]
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired as e:
        return AgentResult(False, 0.0, float(timeout_s), -1, str(e.stdout or ""))
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        return AgentResult(False, 0.0, 0.0, r.returncode, r.stdout + r.stderr)
    return AgentResult(
        ok=r.returncode == 0 and not data.get("is_error", False),
        cost_usd=float(data.get("total_cost_usd", 0.0)),
        duration_s=data.get("duration_ms", 0) / 1000,
        exit_code=r.returncode,
        output=str(data.get("result", "")),
    )
