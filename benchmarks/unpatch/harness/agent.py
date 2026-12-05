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
    # plumber: isolation without --bare (API-key-only auth) or --safe-mode (turns skills off, so
    # /plumber can't run). Project-only settings drop the user's installed plugins, hooks and
    # CLAUDE.md; each run's clone path is new, so auto-memory starts empty. Same flags for every arm.
    cmd = [os.environ.get("CLAUDE_BIN", "claude"), "-p", prompt, "--setting-sources", "project",
           "--strict-mcp-config", "--output-format", "json",
           "--model", model, "--max-budget-usd", str(budget_usd),
           "--permission-mode", "bypassPermissions", "--no-session-persistence"]
    if plugin_dir is not None:
        cmd += ["--plugin-dir", str(plugin_dir)]
    try:
        r = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout_s)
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
