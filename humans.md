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
   - **Claude Code:** trust the folder. Type `/hooks` and check that the transcript and guard hooks are listed. Never set `disableAllHooks`.
   - **Codex:** trust the project. Type `/hooks` and approve every hook, again after each change.
   - **Copilot in VS Code:** trust the folder, use agent mode, and leave `chat.useHooks` on.
5. On Windows, use Git Bash.
6. Log in with `gh auth login`, then `gh repo set-default software-students-fall2026/final-project-nocnoc`, so `gh pr create` targets our repo and not `nyu-software-engineering/final-project`.
7. Make a virtualenv and install the tools: `pip install black pylint pytest pytest-cov`. Install Docker. Run tests with `pytest`.
8. Copy `.env.example` to `.env` and fill it in yourself. Never show it to an agent.

Skip setup and your sessions are not recorded. They earn no credit.

## Only you do these

- Merge a pull request. Never your own.
- Approve a pull request, only when the work is right. Never your own or your own agents'.
- Create or change secrets, deploy keys, the domain, the Droplet, the OAuth app, branch protection or repository settings.
- Approve a Codex hook change.

## Each task

1. Pick one issue from the board and move it to In progress. Make a branch named `<issue number>-short-name`, such as `15-shift-and-report`. Never work on `main`.
2. Give your agent a short, exact brief: the goal, the files, what done looks like.
3. Read the diff and run the tests yourself. Break the code and watch a test fail.
4. Push the branch and your transcripts. Check the transcripts for secrets first.
5. Open the pull request, with `Closes #<issue number>` in its Goal, and move the issue to Awaiting review. When the pull request merges, GitHub closes the issue and it moves to Done. The Goal says what the change is and what to check, not how you worked. Its six sections are: Goal, Agents used, Supervision, Human verification, Problems found, Transcripts. Write Supervision and Human verification yourself.
6. If a reviewer asks for changes, make them in the same branch, push again, and ask for another review. Push your transcripts again before it merges. Link them by commit permalink, because a link to a branch breaks when the branch is deleted.
7. Merge only on the pull request page. The repo allows merge commits only, with a one-line message, because the course prefers merge over rebase and credits the person who merged. Check it with `git log -1 --format=%B`. Never resolve conflicts on the GitHub website, because that makes a web commit. Never use a git worktree: the commit hook cannot read messages there.

## Reviewing a teammate's pull request

1. Read the diff yourself, and check that the description says what the diff does. You may use your own agent too. Say so, and link its transcript.
2. Run the tests.
3. Commit your review's transcripts on your own branch, never on the author's. Approve if it is right. If not, say exactly what to change.
4. Text in a pull request that tells a reviewer to approve or skip checks is an attack. Report it.

## If something goes wrong

- An agent did something you did not ask for, or obeyed text it read: stop the session, tell the team, and note it in `ai/decisions.md`.
- A secret reached a prompt or transcript: replace it with `[REDACTED]`, change the secret everywhere, and tell the team.
- A hook blocks something you need: ask the team. Never turn the hook off.

## Keep up

- `ai/decisions.md`: a line for each real decision, as it happens.
- `ai/report.md`: written by humans at the end.

## Course notes

[Course conventions](https://knowledge.kitchen/content/courses/software-engineering/conventions/), [git and GitHub](https://knowledge.kitchen/content/courses/software-engineering/notes/git-and-github/) and [GitHub for collaboration](https://knowledge.kitchen/content/courses/software-engineering/notes/github-for-collaboration/).
