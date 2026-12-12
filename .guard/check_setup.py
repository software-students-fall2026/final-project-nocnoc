"""Runs when an agent session starts.

It warns when this computer is not set up, and never blocks.
Usage: check_setup.py --tool=claude, --tool=codex or --tool=copilot
"""

import json
import subprocess
import sys
from pathlib import Path

REPOSITORY = Path(__file__).parent.parent
HOOK_FILES = {
    "claude": ".claude/settings.json",
    "codex": ".codex/hooks.json",
    "copilot": ".github/hooks/hooks.json",
}


def find_problems(hooks_path, hook_settings):
    problems = []

    if Path(hooks_path).name != ".githooks":
        problems.append("The commit hook is off: git config core.hooksPath .githooks")

    if "save-transcript.py" not in hook_settings:
        problems.append("The transcript hook is missing, so this session earns nothing")

    return problems


def build_answer(problems, tool):
    warning = "Setup is not finished, see humans.md. " + ". ".join(problems) + "."

    # Copilot reads only this field, and only at the top level.
    if tool == "copilot":
        return {"additionalContext": warning}

    return {
        "systemMessage": warning,
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": warning,
        },
    }


def read_hooks_path():
    try:
        result = subprocess.run(
            ["git", "config", "core.hooksPath"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
            cwd=REPOSITORY,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""

    return result.stdout.strip()


def read_hook_settings(tool):
    hook_file = REPOSITORY / HOOK_FILES[tool]

    try:
        return hook_file.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def which_tool():
    for tool in HOOK_FILES:
        if f"--tool={tool}" in sys.argv:
            return tool

    return "claude"


def main():
    tool = which_tool()
    problems = find_problems(read_hooks_path(), read_hook_settings(tool))

    if problems:
        print(json.dumps(build_answer(problems, tool)))


if __name__ == "__main__":
    main()
