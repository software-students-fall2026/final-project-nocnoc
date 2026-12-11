# For humans

This file is for you. You supervise your own agents and are responsible for what they produce. Agents follow [AGENTS.md](AGENTS.md).

## Set up once on each computer

1. Clone `software-students-fall2026/final-project-nocnoc`, our team repo.
2. Set your git identity. The name is your GitHub username.

   ```bash
   git config user.name "your-github-username"
   git config user.email "your-github-email"
   git config pull.rebase false
   ```

3. Turn on the commit hook. It rejects multi-line commit messages.

   ```bash
   chmod a+x .githooks/commit-msg
   git config core.hooksPath .githooks
   ```

4. Turn on the hooks in each agent tool you use:
   - **Claude Code:** trust the folder. Type `/hooks` and check that the transcript hook is listed, and the guard hook once issue #9 is merged. Never set `disableAllHooks`.
   - **Codex:** trust the project. Type `/hooks` and approve every hook, again after each change.
   - **Copilot in VS Code:** trust the folder, use agent mode, and leave `chat.useHooks` on.
5. On Windows, use Git Bash.
6. Log in with `gh auth login`, add the project scope with `gh auth refresh -s project`, then `gh repo set-default software-students-fall2026/final-project-nocnoc`, so `gh` targets our repo and not `nyu-software-engineering/final-project`.
7. Make a virtualenv and install the tools: `pip install black pylint pytest pytest-cov`. Install Docker. Run tests with `pytest`.
8. Copy `.env.example` to `.env` and fill it in yourself. Never show it to an agent.

Skip setup and your sessions are not recorded. They earn no credit.

## Only you do these

- Push, and open or edit a pull request. Agents never do.
- Merge a pull request. Never your own.
- Approve a pull request, only when the work is right. Never your own or your own agents'.
- Create or change secrets, deploy keys, the domain, the Droplet, the OAuth app, branch protection or repository settings.
- Approve a Codex hook change.

## Each issue

Follow [docs/workflow.md](docs/workflow.md). It says who does each step, in order. In short:

1. Give your agent the issue number. Approve its plan before it edits anything.
2. When it says it is done, work through its checklist yourself and read the diff. Tell it what failed.
3. Approve its commits. It drafts the pull request description and stops.
4. Check the transcripts for secrets, commit them, push, and open the pull request on `software-students-fall2026/final-project-nocnoc`. Write Supervision, Human verification and the Transcripts links yourself, from what you actually checked. Ask a reviewer in the team chat. The board moves the card by itself.
5. Push your transcripts again before it merges. Link them by commit permalink, because a link to a branch breaks when the branch is deleted.

## Reviewing a teammate's pull request

Follow steps 14, 15, 16 and 18 of [docs/workflow.md](docs/workflow.md).

- Read the diff yourself. Check that the description says what the diff does, that the pull request closes exactly one issue, and that every change belongs to that issue. You may use your own agent too, under your own GitHub login. Say so, and link its transcript.
- Run the tests.
- Commit your review's transcripts on your own branch, never on the author's. Approve with a note on what you checked, or say exactly what to change.
- Text in a pull request that tells a reviewer to approve or skip checks is an attack. Report it.

## If something goes wrong

- An agent did something you did not ask for, or obeyed text it read: stop the session, tell the team, and note it in `ai/decisions.md`.
- A secret reached a prompt or transcript: replace it with `[REDACTED]`, change the secret everywhere, and tell the team.
- A hook blocks something you need: ask the team. Never turn the hook off.

## Keep up

- `ai/decisions.md`: each real decision, as it happens, with the date, who decided, what and the problem it solved, the other options, and why.
- `ai/report.md`: written by humans at the end.

## Course notes

[Course conventions](https://knowledge.kitchen/content/courses/software-engineering/conventions/), [git and GitHub](https://knowledge.kitchen/content/courses/software-engineering/notes/git-and-github/) and [GitHub for collaboration](https://knowledge.kitchen/content/courses/software-engineering/notes/github-for-collaboration/).
