import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / ".guard" / "check_setup.py"
HOOK_FILES = {
    "claude": ".claude/settings.json",
    "codex": ".codex/hooks.json",
    "copilot": ".github/hooks/hooks.json",
}


@pytest.fixture(name="repository")
def make_repository(tmp_path):
    """A copy of the script in a new repository that is set up correctly."""
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    change_git_config(tmp_path, "core.hooksPath", ".githooks")
    (tmp_path / ".guard").mkdir()
    shutil.copy(SCRIPT, tmp_path / ".guard")

    for name in HOOK_FILES.values():
        hook_file = tmp_path / name
        hook_file.parent.mkdir(parents=True)
        hook_file.write_text("python save-transcript.py", encoding="utf-8")

    return tmp_path


def change_git_config(repository, *arguments):
    subprocess.run(["git", "-C", repository, "config", *arguments], check=True)


def run_check(repository, *arguments):
    result = subprocess.run(
        [sys.executable, repository / ".guard" / "check_setup.py", *arguments],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0

    return result.stdout


@pytest.mark.parametrize("tool", HOOK_FILES)
def test_finished_setup_is_silent(repository, tool):
    assert run_check(repository, f"--tool={tool}") == ""


@pytest.mark.parametrize(
    "change",
    [["core.hooksPath", "elsewhere"], ["--unset", "core.hooksPath"]],
    ids=["wrong", "never_set"],
)
def test_bad_hooks_path_warns_the_person_and_the_agent(repository, change):
    change_git_config(repository, *change)

    answer = json.loads(run_check(repository, "--tool=claude"))

    assert "core.hooksPath" in answer["systemMessage"]
    assert "core.hooksPath" in answer["hookSpecificOutput"]["additionalContext"]


@pytest.mark.parametrize("tool", ["claude", "codex"])
def test_missing_transcript_hook_warns(repository, tool):
    (repository / HOOK_FILES[tool]).write_text("{}", encoding="utf-8")

    answer = json.loads(run_check(repository, f"--tool={tool}"))

    assert "transcript hook" in answer["systemMessage"]
    assert "core.hooksPath" not in answer["systemMessage"]


def test_missing_hook_file_warns_copilot_at_the_top_level(repository):
    (repository / HOOK_FILES["copilot"]).unlink()

    answer = json.loads(run_check(repository, "--tool=copilot"))

    assert "transcript hook" in answer["additionalContext"]


@pytest.mark.parametrize("arguments", [[], ["--tool=other"]], ids=["none", "unknown"])
def test_missing_or_unknown_tool_is_checked_as_claude(repository, arguments):
    (repository / HOOK_FILES["claude"]).write_text("{}", encoding="utf-8")

    answer = json.loads(run_check(repository, *arguments))

    assert "transcript hook" in answer["systemMessage"]


def test_unreadable_characters_do_not_crash(repository):
    (repository / HOOK_FILES["claude"]).write_bytes(b"\xff\xfe")

    answer = json.loads(run_check(repository, "--tool=claude"))

    assert "transcript hook" in answer["systemMessage"]
