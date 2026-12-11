import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD_PATH = Path(__file__).parent.parent / ".guard" / "guard.py"

spec = importlib.util.spec_from_file_location("guard", GUARD_PATH)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def run_bash(command, branch="setup"):
    call = {"tool_name": "Bash", "tool_input": {"command": command}}
    return guard.check_call(call, branch)


def run_tool(tool_name, **arguments):
    return guard.check_call({"tool_name": tool_name, "tool_input": arguments})


def decision_of(verdict):
    return verdict[0] if verdict else None


@pytest.mark.parametrize(
    "command",
    [
        "cat .env",
        "cat .ENV",
        "cat ./app/.env.local",
        "git show HEAD:.env",
        "cat ~/.ssh/id_ecdsa",
        "printenv",
        "docker compose config",
        "gh auth token",
        "git rebase main",
        "git -C . rebase main",
        "git pull --rebase",
        "git status && git push --force origin work",
        "git push --mirror",
        "git push origin HEAD:main",
        "git push origin HEAD:refs/heads/main",
        "git push -f",
        "git commit --no-verify -m x",
        "git commit -n -m x",
        "git commit -nm x",
        "git commit --amend -m x",
        'git commit -m "one" -m "two"',
        'git commit -m "one\n\nCo-Authored-By: someone"',
        'git commit -m "$(cat <<EOF\none\nEOF\n)"',
        "git -c core.hooksPath=/dev/null commit -m x",
        "git config core.hooksPath /dev/null",
        "git worktree add ../other",
        "gh pr merge 3",
        "gh -R a/b pr merge 3",
        "gh pr review 3 --approve",
        "gh api -X DELETE repos/a/b/branches/main/protection",
        "gh api graphql -f query=mutation",
        "gh secret set X",
        "echo x > ai/transcripts/me/a.jsonl",
        "git rm -r ai/transcripts",
    ],
)
def test_bad_command_is_blocked(command):
    assert decision_of(run_bash(command)) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "cat .env.example",
        "pytest -q",
        'git commit -m "add stamps"',
        "git commit -m 'ignore .env in docker'",
        "git add ai/transcripts/me 2>&1 && git commit -m 'add transcripts'",
        "git status",
        "git log --oneline -5",
        "docker compose --env-file .env up -d",
        "gh api repos/o/r/pulls/3/reviews",
        "gh pr view 3",
    ],
)
def test_good_command_is_allowed(command):
    assert run_bash(command) is None


@pytest.mark.parametrize(
    "command",
    [
        "git reset --hard",
        "git clean -fd",
        "sed -i '' s/a/b/ .claude/settings.json",
    ],
)
def test_risky_command_asks_a_human(command):
    assert decision_of(run_bash(command)) == "ask"


@pytest.mark.parametrize("command", ['git commit -m "x"', "git push origin feature"])
def test_commit_or_push_on_main_is_blocked(command):
    assert decision_of(run_bash(command, branch="main")) == "deny"


def test_reading_env_file_is_blocked():
    assert decision_of(run_tool("Read", file_path="/work/app/.env")) == "deny"


def test_reading_env_on_windows_is_blocked():
    assert decision_of(run_tool("Read", file_path="C:\\work\\.env")) == "deny"


def test_transcript_edit_is_blocked():
    assert (
        decision_of(run_tool("Edit", file_path="/w/ai/transcripts/me/a.jsonl"))
        == "deny"
    )


def test_notebook_edit_of_transcript_is_blocked():
    path = "/w/ai/transcripts/me/a.ipynb"
    assert decision_of(run_tool("NotebookEdit", notebook_path=path)) == "deny"


def test_copilot_edit_list_is_checked():
    files = ["/w/docs/a.md", "/w/.automations/config.json"]
    assert decision_of(run_tool("editFiles", files=files)) == "deny"


def test_workflow_edit_asks_a_human():
    path = "/work/.github/workflows/game-web.yml"
    assert decision_of(run_tool("Edit", file_path=path)) == "ask"


def test_writing_about_env_in_a_doc_is_allowed():
    call = {
        "tool_name": "Write",
        "tool_input": {"file_path": "/work/docs/a.md", "content": "copy .env.example"},
    }
    assert guard.check_call(call) is None


def test_unreadable_call_is_blocked():
    result = subprocess.run(
        [sys.executable, str(GUARD_PATH)],
        input="not json",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2


def run_guard_as(tool, command):
    call = {"tool_name": "Bash", "tool_input": {"command": command}}
    return subprocess.run(
        [sys.executable, str(GUARD_PATH), f"--tool={tool}"],
        input=json.dumps(call),
        capture_output=True,
        text=True,
        check=False,
    )


def test_codex_cannot_ask_so_other_risks_are_blocked():
    assert run_guard_as("codex", "git reset --hard").returncode == 2


@pytest.mark.parametrize(
    "command",
    [
        "git push -u origin feature",
        "gh pr create --title x",
        "gh pr edit 42 --body x",
        "gh pr close 42",
    ],
)
def test_agent_never_pushes_or_opens_a_pull_request(command):
    assert decision_of(run_bash(command)) == "deny"


@pytest.mark.parametrize(
    "command",
    ["gh pr list --search review-requested:@me", "gh pr view 42", "gh pr diff 42"],
)
def test_reading_pull_requests_is_allowed(command):
    assert run_bash(command) is None


def test_push_exits_with_a_block_in_every_tool():
    for tool in ("claude", "codex", "copilot"):
        assert run_guard_as(tool, "git push -u origin feature").returncode == 2
