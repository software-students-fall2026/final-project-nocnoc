"""Runs before every agent tool call.

It blocks what an agent must never do, and asks a human about what needs one.
The tool call arrives as JSON on stdin. Exit code 2 blocks the call.
Usage: guard.py --tool=claude, --tool=codex or --tool=copilot
"""

import json
import re
import shlex
import subprocess
import sys

DENY = "deny"
ASK = "ask"

HUMANS_ONLY = "Only a human does this. Stop and ask your supervisor."
PUSH_REASON = "Pushing a branch needs your supervisor's OK."

# A secret file name such as .env or id_rsa. The .env.example file is fine.
SECRET_FILE = re.compile(
    r"""
    (^|[\s/'"=:])
    (
        \.env(\.(?!example)[\w.-]*)?
        | [\w.-]*\.pem
        | id_rsa | id_ed25519 | id_ecdsa
        | \.docker/config\.json
        | \.aws/credentials
    )
    ($|[\s'";|&)])
    """,
    re.VERBOSE | re.IGNORECASE,
)

# Commands that print secrets without naming a file.
SECRET_COMMAND = re.compile(
    r"(^|[;&|]\s*)(printenv|env)\s*($|[;&|])"
    r"|\bdocker\s+compose\s+config\b"
    r"|\bdocker\s+inspect\b"
    r"|\bgh\s+auth\s+token\b",
    re.IGNORECASE,
)

COMMIT_MESSAGE = re.compile(r"""-m\s*(?:"[^"]*"|'[^']*')""")
ENV_FILE_FLAG = re.compile(r"--env-file[ =]\S+")

GH_PULL_REQUEST_ACTION = re.compile(r"\bgh\b[^|;&]*\bpr\b[^|;&]*\b(merge|review)\b")
GH_PULL_REQUEST_CREATE = re.compile(r"\bgh\b[^|;&]*\bpr\b[^|;&]*\bcreate\b")
GH_API_THAT_CHANGES = re.compile(
    r"\bgh\s+api\b.*\s(-X|--method|-f|-F|--field|--raw-field|--input)\b"
)
GH_SETTINGS = re.compile(
    r"\bgh\s+(secret|variable|ruleset)\b|\bgh\s+repo\s+(edit|delete)\b"
)

CHANGES_A_FILE = re.compile(
    r"((?<!\d)>(?!&)|\bsed\s+-i|\btee\b|\brm\b|\bmv\b|\bcp\b|\bchmod\b"
    r"|\btruncate\b|\bperl\s+-pi\b|\bgit\s+rm\b)"
)
PATCH_FILE_LINE = re.compile(r"^\*\*\* (?:Update|Add|Delete) File: (.+)$", re.MULTILINE)
MAIN_BRANCH = re.compile(r"(^|:)(refs/heads/)?(main|master)$")
SHELL_BREAK = re.compile(r"[&|;()]+")
SHORT_FLAGS_WITH_N = re.compile(r"-[a-zA-Z]*n[a-zA-Z]*")
HOOKS_PATH_SETTING = re.compile(r"core\.hooksPath", re.IGNORECASE)

NEVER_CHANGE = (".automations/", "ai/transcripts")
ASK_BEFORE_CHANGING = (
    ".claude/",
    ".codex/",
    ".cursor/",
    ".github/",
    ".githooks/",
    ".guard/",
    "AGENTS.md",
    "CLAUDE.md",
    "humans.md",
    "Caddyfile",
    "docker-compose",
    "deploy.sh",
)

READ_ONLY_TOOLS = ("Read", "Grep", "Glob", "view")
PATH_KEYS = ("file_path", "path", "filePath", "notebook_path")
PROTECTED_BRANCHES = ("main", "master")
GIT_OPTIONS_WITH_A_VALUE = ("-C", "-c", "--git-dir", "--work-tree")
FORCE_FLAGS = ("-f", "--force", "--force-with-lease", "--delete", "--mirror")
MESSAGE_FLAGS = ("-m", "--message")


def deny(reason):
    return DENY, reason


def ask(reason):
    return ASK, reason


def split_words(command):
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        return list(lexer)
    except ValueError:
        return command.split()


def until_shell_break(words):
    for position, word in enumerate(words):
        if SHELL_BREAK.fullmatch(word):
            return words[:position]

    return words


def drop_git_options(arguments):
    while arguments and arguments[0].startswith("-"):
        how_many = 2 if arguments[0] in GIT_OPTIONS_WITH_A_VALUE else 1
        arguments = arguments[how_many:]

    return arguments


def find_git_calls(command):
    """Return the arguments of every git call, such as ["push", "origin", "main"]."""
    words = split_words(command)
    calls = []

    for position, word in enumerate(words):
        if word == "git":
            arguments = until_shell_break(words[position + 1 :])
            calls.append(drop_git_options(arguments))

    return calls


def check_push(flags):
    if any(flag in FORCE_FLAGS or flag.startswith("+") for flag in flags):
        return deny("Never force-push, mirror or delete a remote branch.")

    if any(MAIN_BRANCH.search(flag) for flag in flags):
        return deny("Never push to main.")

    return ask(PUSH_REASON)


def check_commit(flags, command):
    messages = [flag for flag in flags if flag in MESSAGE_FLAGS]

    if any(SHORT_FLAGS_WITH_N.fullmatch(flag) for flag in flags):
        return deny("Never skip a hook with -n.")

    if "--amend" in flags:
        return deny("Never amend. Make a new commit.")

    if len(messages) > 1 or "<<" in command:
        return deny("A commit message is one line. No second -m and no heredoc.")

    if any("\n" in flag for flag in flags):
        return deny("A commit message is one line.")

    if re.search(r"co-authored-by", command, re.IGNORECASE):
        return deny("No Co-Authored-By trailer. Name the agent in the pull request.")

    return None


def check_forbidden(subcommand, flags, command):
    if "--no-verify" in flags:
        return deny("Never skip a hook with --no-verify.")

    if subcommand == "rebase" or (subcommand == "pull" and "--rebase" in flags):
        return deny("Never rebase.")

    if subcommand == "worktree" and "add" in flags:
        return deny(
            "Never use a git worktree. The commit hook cannot read messages there."
        )

    if HOOKS_PATH_SETTING.search(command):
        return deny("Never change the git hooks path.")

    return None


def check_branch(subcommand, branch):
    if subcommand in ("commit", "push") and branch in PROTECTED_BRANCHES:
        return deny("Never commit or push on main. Make a feature branch first.")

    return None


def check_git_call(arguments, command, branch):
    if not arguments:
        return None

    subcommand, flags = arguments[0], arguments[1:]

    verdict = check_forbidden(subcommand, flags, command) or check_branch(
        subcommand, branch
    )
    if verdict:
        return verdict

    if subcommand == "push":
        return check_push(flags)

    if subcommand == "commit":
        return check_commit(flags, command)

    if subcommand == "clean" or (subcommand == "reset" and "--hard" in flags):
        return ask("This throws work away.")

    return None


def check_git(command, branch):
    for arguments in find_git_calls(command):
        verdict = check_git_call(arguments, command, branch)
        if verdict:
            return verdict

    return None


def check_secrets(text):
    if SECRET_FILE.search(text):
        return deny("Never read or print .env or key files.")

    return None


def check_secret_command(command):
    text = COMMIT_MESSAGE.sub("", command)
    text = ENV_FILE_FLAG.sub("", text)

    if SECRET_COMMAND.search(text):
        return deny("Never print the environment or secrets.")

    return check_secrets(text)


def check_github(command):
    if GH_PULL_REQUEST_ACTION.search(command) or GH_API_THAT_CHANGES.search(command):
        return deny(HUMANS_ONLY)

    if GH_SETTINGS.search(command):
        return deny(HUMANS_ONLY)

    if GH_PULL_REQUEST_CREATE.search(command):
        return ask(
            "Open the pull request against our team repo, never the instructor's."
        )

    return None


def check_protected_files_in_command(command):
    if not CHANGES_A_FILE.search(command):
        return None

    for folder in NEVER_CHANGE:
        if folder in command:
            return deny(f"Never change {folder}")

    if any(name in command for name in ASK_BEFORE_CHANGING):
        return ask("Only change this file when the task says to.")

    return None


def check_command(command, branch):
    checks = (
        check_secret_command,
        check_github,
        check_protected_files_in_command,
    )

    for check in checks:
        verdict = check(command)
        if verdict:
            return verdict

    return check_git(command, branch)


def check_path(path, tool):
    path = path.replace("\\", "/")

    verdict = check_secrets(path)
    if verdict or tool in READ_ONLY_TOOLS:
        return verdict

    for folder in NEVER_CHANGE:
        if folder in path:
            return deny(f"Never change {folder}")

    if any(name in path for name in ASK_BEFORE_CHANGING):
        return ask("Only change this file when the task says to.")

    return None


def read_tool_call(data):
    """Return the tool name, the shell command, and the file paths of a tool call."""
    tool = data.get("tool_name") or data.get("toolName") or ""
    arguments = data.get("tool_input") or data.get("toolArgs") or {}

    if isinstance(arguments, str):
        arguments = json.loads(arguments)

    command = arguments.get("command") or arguments.get("cmd") or ""
    if isinstance(command, list):
        command = " ".join(command)

    patch = command or arguments.get("input") or ""
    paths = [arguments[key] for key in PATH_KEYS if isinstance(arguments.get(key), str)]
    paths += [path for path in arguments.get("files", []) if isinstance(path, str)]
    paths += PATCH_FILE_LINE.findall(patch)

    return tool, command, paths


def pick_strongest(verdicts):
    verdicts = [verdict for verdict in verdicts if verdict]

    for verdict in verdicts:
        if verdict[0] == DENY:
            return verdict

    return verdicts[0] if verdicts else None


def check_call(data, branch=""):
    tool, command, paths = read_tool_call(data)
    is_patch = command.startswith("*** Begin Patch")

    verdicts = [check_path(path, tool) for path in paths]
    if command and not is_patch:
        verdicts.append(check_command(command, branch))

    return pick_strongest(verdicts)


def current_branch():
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""

    return result.stdout.strip()


def which_tool():
    for argument in sys.argv:
        if argument.startswith("--tool="):
            return argument.split("=", 1)[1]

    return "claude"


def answer_ask(reason):
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "ask",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )


def block(reason):
    print(reason, file=sys.stderr)
    sys.exit(2)


def main():
    try:
        verdict = check_call(json.load(sys.stdin), current_branch())
    except (ValueError, AttributeError, TypeError) as error:
        block(f"Guard could not read this call, so it is blocked: {error}")

    if not verdict:
        return

    decision, reason = verdict

    if decision == DENY:
        block(reason)

    # Codex cannot ask. Its rules file prompts for pushes. Block the rest.
    if which_tool() == "codex":
        if reason != PUSH_REASON:
            block(f"{reason} Codex cannot ask, so a human must do this.")
        return

    answer_ask(reason)


if __name__ == "__main__":
    main()
