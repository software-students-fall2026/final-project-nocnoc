# Decisions

## 2026-12-11: The game
Decided by Rishi. "Homework, Please", a Papers Please-style game about an AI policy that goes stale, with two modes, The Week and Peer Review. This gives the class project a story and a reason for two services. Other options: a quiz game, a plain grader. Chosen for the stronger theme.

## 2026-12-11: Claude Code as our agent
Decided by Rishi. Claude Code (Sonnet 5.5 for the work, Opus for independent reviews), because the course's transcript hooks record it. Other options: Codex and Copilot, which the repo also supports. Chosen because the supervisor already knew it.

## 2026-12-11: Four containers on one Droplet
Decided by Rishi. Caddy, game-web, submission-service and MongoDB. Meets the three-subsystem rule and keeps deployment on one machine. Other option: a managed database. Chosen for lower cost.

## 2026-12-11: Sign in with GitHub through Authlib
Decided by Rishi. One production OAuth app and one dev app for each person. No passwords to store. Other option: our own accounts. Chosen for safety.

## 2026-12-11: Lounges update by polling
Decided by Rishi. htmx polls every 2 seconds. Other option: Socket.IO. Chosen because it is simpler and has fewer moving parts.

## 2026-12-11: The Dean's paper follows the policy
Decided by Rishi. Referring it is defiance and ends the run as Whistleblower. Other option: exempting staff papers. Chosen to keep the rule consistent.

## 2026-12-11: Fruit baskets
Decided by Rishi. Capped at 2 per story, and best score counts points earned. Prevents buying a win. Other option: no cap, which lets money decide the game.

## 2026-12-11: Deploys use a forced-command deploy.sh
Decided by Rishi. Images stay on Docker Hub, with no TLS pin. The deploy key can run only that script. Other option: an open SSH deploy. Chosen to limit what a leaked key can do.

## 2026-12-11: Agents are gated by a guard hook
Decided by Rishi. `.guard/guard.py` runs in Claude, Codex and Copilot, with GitHub branch protection as the backstop. A rule in a doc can be ignored, a hook cannot. Other option: instructions only. The hook is not wired into the tools yet; that is issue #9.

## 2026-12-11: No Co-Authored-By trailers or "Generated with" footers
Decided by Rishi. The course requires single-line commits. Agents are named in the pull request instead. Other option: the trailer many agents add by default, which the commit hook rejects.

## 2026-12-11: Expert advice only from people with a track record
Decided by Rishi. Where it conflicted with our rules (15-line functions, few comments), we kept ours. The problem: advice from outside conflicted with our rules. Other option: follow the experts. Why: advice from outside the course is a source, not a rule.

## 2026-12-11: Pull requests merge by merge commit only
Decided by Rishi. One-line message, squash and rebase off, and main needs one approval from someone other than the author. The course's [git and GitHub notes](https://knowledge.kitchen/content/courses/software-engineering/notes/git-and-github/) prefer merge over rebase to keep history, and the gitlogstats `merges` column credits whoever made the merge commit. Other option: squash, which credits no merger.

## 2026-12-11: Agents never push or open pull requests
Decided by Rishi. The supervisor pushes and opens each pull request, and writes Supervision and Human verification from their own checks. The agent drafts the rest. This makes the supervisor accountable for every pull request. Other option: agents open pull requests, which the course allows. Once wired in, the guard blocks push, `gh pr create` and `gh pr edit`.

## 2026-12-11: One written workflow
Decided by Rishi. [docs/workflow.md](../docs/workflow.md) has 19 steps from issue to merge, each naming who acts: plan approval, a verification checklist after an independent review, then commits. `AGENTS.md` and `humans.md` link to it so rules are stated once. Other option: rules spread across both files, which had contradictions.

## 2026-12-11: The board moves cards by itself
Decided by Rishi. A pull request linked to an issue moves its card to Awaiting review, requested changes move it back to In progress, and a merge moves it to Done. The agent moves its issue's card to In progress when it creates the branch. A person forgetting a drag would leave the board wrong. The agent moves the card to In progress at the start and when changes are asked for. The board does the rest, but only the linked-pull-request and closed-issue moves are checked. Other options: the supervisor drags every card, or a GitHub Action with a project token, which needs a secret and a workflow file to maintain.

## 2026-12-11: One pull request closes one issue
Decided by Rishi. Each pull request has one `Closes #<number>` and covers only that issue's scope, and the reviewer sends back one that does not. This keeps pull requests small enough to review and ties each card to its change. Other option: one pull request for several related issues.

## 2026-12-12: Guard's chained-command hole gets its own issue
Decided by Christina. Chained commands get the first verdict: I ran the guard by hand, and `git push --force origin x` gives "deny" while `git reset --hard && git push --force origin x` gives "ask". Other option: fix it in #9. Chosen to keep #9 in scope; "ask" still stops for a person. Tracked in #44.

## 2026-12-12: Copilot and Codex covered by the guard hook only
Decided by Christina. No one on our team uses Copilot or Codex, so we rely on the guard hook to block `.env` reads and `.automations/` edits for them. We found no repo-level deny file for Copilot, and we removed the Codex permission file because it's a beta feature none of us could test. Other option: keep researching or keep the untested file. Chosen because it's not worth the work for tools we don't use. If someone starts using one, they should test the hook first.

## 2026-12-12: The guard blocks when it cannot run
Decided by Christina. In Claude, and in the Mac and Linux commands for Codex and Copilot, the guard's hook command picks one Python first, then turns any failure into a block. The Windows commands for Codex and Copilot do not. The problem: the `python3 X || python X` pattern of the other hooks loses a block on a computer with no `python`, because the second half fails with a code that Claude ignores. Other option: copy that pattern. Chosen because a guard that fails silently is worse than one that stops work.

## 2026-12-12: All five teammates are code owners
Decided by Christina. Any teammate but the author can approve a change to `.github/`, `.claude/` or `.guard/`. The problem: GitHub does not let an owner approve their own pull request. Other option: two owners, which makes every such change wait for one person.

## 2026-12-12: Claude's permission settings also deny git push and git rebase
Decided by Christina. The course says to block rebase and force-push in the tool's permission settings, and our guard alone gives a chained force-push only "ask". Other option: rely on the guard only. Chosen to follow the course rule and add a second layer; agents never push anyway, so blocking all of git push costs nothing.
