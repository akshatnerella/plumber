#!/usr/bin/env python3
"""Stands in for the `claude` CLI in harness tests.

FAKE_CLAUDE_LOG     append argv as one JSON line per call
FAKE_CLAUDE_ACTION  Python file to exec in the current directory (the agent's "work")
FAKE_CLAUDE_EXIT    if "1": print garbage and exit 1
"""
import json
import os
import sys

if os.environ.get("FAKE_CLAUDE_LOG"):
    with open(os.environ["FAKE_CLAUDE_LOG"], "a") as f:
        f.write(json.dumps(sys.argv[1:]) + "\n")

if os.environ.get("FAKE_CLAUDE_EXIT") == "1":
    print("boom")
    sys.exit(1)

if os.environ.get("FAKE_CLAUDE_ACTION"):
    prompt = sys.argv[sys.argv.index("-p") + 1]
    exec(open(os.environ["FAKE_CLAUDE_ACTION"]).read(), {"PROMPT": prompt, "__name__": "__action__"})

print(json.dumps({"type": "result", "is_error": False, "duration_ms": 50, "total_cost_usd": 0.01, "result": "done"}))
