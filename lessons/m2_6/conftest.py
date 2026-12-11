"""Import the implementation under test from LAB_DIR (default: the current directory).

Learners run:   pytest -q                       (tests and provided checkers copied next to their own work)
Reference run:  not available here (the reference solution is held back in the learner edition).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_DIR = os.path.abspath(os.environ.get("LAB_DIR", "."))
for p in (LAB_DIR, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

# Where the tests look for the learner's artifacts, relative to LAB_DIR unless the variable is already set.
for var, rel in {"SKILL_PATH": "coc-plugin/skills/refund-triage/SKILL.md", "AGENT_PATH": "coc-plugin/agents/refund-reviewer.md", "HOOK_SCRIPT": "coc-plugin/hooks/block_destructive.py", "HOOKS_JSON": "coc-plugin/hooks/hooks.json", "POST_HOOK_SCRIPT": "coc-plugin/hooks/log_edit.py", "STOP_HOOK_SCRIPT": "coc-plugin/hooks/stop_gate.py", "FORK_SKILL_PATH": "coc-plugin/skills/refund-audit/SKILL.md", "WORKFLOW": ".github/workflows/coc-review.yml", "PLUGIN_DIR": "coc-plugin", "MANAGED_SETTINGS": "managed-settings.example.json"}.items():
    os.environ.setdefault(var, os.path.join(LAB_DIR, rel))
