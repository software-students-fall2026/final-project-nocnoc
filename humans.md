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
   - **Claude Code:** trust the folder. Type `/hooks` and check that the transcript hook and the guard hook are listed. Never set `disableAllHooks`.
   - **Codex:** trust the project. Type `/hooks` and approve every hook, again after each change.
   - **Copilot in VS Code:** trust the folder, use agent mode, and leave `chat.useHooks` on.
5. On Windows, use Git Bash.
6. Log in with `gh auth login`, add the project scope with `gh auth refresh -s project`, then `gh repo set-default software-students-fall2026/final-project-nocnoc`, so `gh` targets our repo and not `nyu-software-engineering/final-project`.
7. Install Docker, Python 3.14 and Node.js 24. Make one virtualenv at the repo root and run `pip install -r game-web/requirements-dev.txt`, then `pip install -r submission-service/requirements-dev.txt`, as CI does. The two services pin different pydantic versions, so one `pip install` with both files fails. One virtualenv with both brings pytest, black, pylint and every package, so `pylint game-web submission-service` passes from the root. The README's Tests section makes one virtualenv in each service instead, which is enough to run one service's tests.
8. Run the game locally with `.env.example` as it is, as in [Run it locally](README.md#run-it-locally). If you keep your own `.env`, never show it to an agent.

Skip setup and your sessions are not recorded. They earn no credit.

## Only you do these

- Push, and edit a pull request. Agents never do.
- Write Supervision and Human verification. Your agent opens the pull request only after you say yes to the whole description.
- Merge a pull request. Never your own, except the review transcripts pull request (R6).
- Approve a pull request, only when the work is right. Never your own or your own agents'.
- Create or change secrets, deploy keys, the AWS project and its stack, branch protection or repository settings. How the game is deployed and redeployed is in [docs/deployment.md](docs/deployment.md).
- Approve a Codex hook change.

## Each issue

Follow [docs/workflow.md](docs/workflow.md). It says who does each step, in order. In short:

1. Give your agent the issue number, or several when you want several issues in one pull request, the main issue first. Approve its plan before it edits anything.
2. When it says it is done, work through its checklist yourself and read the diff. Tell it what failed.
3. Approve its commits. It drafts the pull request description and asks you for Supervision and Human verification.
4. Write those two sections in your own words, from what you actually checked. The template's notes list what the course looks for.
5. Check the transcripts for secrets and tell your agent. It commits them, and you push.
6. Read the whole description, with its Transcripts links, and say yes only when it is right. Your agent then opens the pull request, and the guard shows you the description once more. In Codex, you run the command yourself. Ask a reviewer in the team chat. The board moves the cards by itself.
7. End every session with the hand-in: close the session, check the new transcript changes for secrets, commit them yourself as `add transcripts`, push, and update the Transcripts links on the pull request page. Link them by commit permalink, because a link to a branch breaks when the branch is deleted. Do it once more after the reviewer approves, then tell them it is ready to merge.
8. Once it has merged, open a pull request from your reviewer's `review-<pull request number>` branch into `main`, if they have one. Fill each of the six sections with one line, as R6 in the workflow says. They approve it, and you merge it.

## Reviewing a teammate's pull request

Follow the review flow in [docs/workflow.md](docs/workflow.md), and merge only after the author says it is ready.

- Read the diff yourself. Check that the description says what the diff does, and that every change belongs to an issue the pull request closes. You may use your own agent too, under your own GitHub login. Say so, and link its transcript.
- Run the tests.
- Commit your review's transcripts on a branch of your own, never on the author's: `review-<pull request number>` from `main`, in its own session, never inside a session for another issue. Close your session first and commit them yourself, as in the hand-in. Approve with a note on what you checked, or say exactly what to change. After the merge, the author opens a pull request from your review branch into `main`. Approve it so your transcripts land there too.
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
