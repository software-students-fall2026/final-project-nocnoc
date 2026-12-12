import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).parent.parent
GUARD_FILES = {
    "claude": ".claude/settings.json",
    "codex": ".codex/hooks.json",
    "copilot": ".github/hooks/guard.json",
}


def read_event(name, event):
    settings = json.loads((REPOSITORY / name).read_text(encoding="utf-8"))
    return json.dumps(settings["hooks"].get(event, []))


@pytest.mark.parametrize("tool", GUARD_FILES)
def test_guard_runs_before_every_tool_call(tool):
    hooks = read_event(GUARD_FILES[tool], "PreToolUse")

    assert f"guard.py --tool={tool}" in hooks.replace('\\"', "")
    assert "matcher" not in hooks


@pytest.mark.parametrize("tool", GUARD_FILES)
def test_setup_check_runs_at_session_start(tool):
    hooks = read_event(GUARD_FILES[tool], "SessionStart")

    assert f"check_setup.py --tool={tool}" in hooks.replace('\\"', "")


@pytest.mark.parametrize(
    "name, event",
    [
        (".claude/settings.json", "Stop"),
        (".claude/settings.json", "SessionEnd"),
        (".codex/hooks.json", "Stop"),
        (".codex/hooks.json", "SessionEnd"),
        (".github/hooks/hooks.json", "Stop"),
    ],
)
def test_instructor_transcript_hook_is_still_there(name, event):
    assert "save-transcript.py" in read_event(name, event)


@pytest.mark.parametrize(
    "rule",
    [
        "Read(/**/.env)",
        "Edit(/.automations/**)",
        "Bash(git rebase *)",
        "Bash(git pull --rebase *)",
        "Bash(git push *)",
        "PowerShell",
    ],
)
def test_claude_permission_rules_deny(rule):
    text = (REPOSITORY / ".claude/settings.json").read_text(encoding="utf-8")

    assert rule in json.loads(text)["permissions"]["deny"]


def test_claude_guard_blocks_when_there_is_no_python():
    hooks = json.loads(read_event(".claude/settings.json", "PreToolUse"))
    command = hooks[0]["hooks"][0]["command"]

    result = subprocess.run(
        [shutil.which("bash"), "-c", f"PATH=/nowhere; {command}"],
        capture_output=True,
        check=False,
    )

    assert result.returncode == 2


@pytest.mark.parametrize(
    "pattern",
    ['["git", "rebase"]', '["git", "pull", "--rebase"]', '["git", "push"]'],
)
def test_codex_rules_forbid(pattern):
    rules = (REPOSITORY / ".codex/rules/git.rules").read_text(encoding="utf-8")

    assert f'pattern = {pattern},\n    decision = "forbidden"' in rules
