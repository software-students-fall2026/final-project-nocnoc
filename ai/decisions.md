# Decisions

One line for each real decision, as it happens.

- 2026-12-11: The game is "Homework, Please", a Papers Please-style game about an AI policy that goes stale. Two modes: The Week and Peer Review.
- 2026-12-11: Four containers on one Droplet: Caddy, game-web, submission-service, MongoDB.
- 2026-12-11: Sign in with GitHub through Authlib. One production OAuth app, and one dev app for each person.
- 2026-12-11: Lounges update by htmx polling every 2 seconds. No Socket.IO.
- 2026-12-11: The Dean's paper is graded by the policy. Referring it is defiance and ends the run as Whistleblower.
- 2026-12-11: Fruit baskets are capped at 2 per story. Best score counts points earned.
- 2026-12-11: Deploys use a forced-command `deploy.sh`. Images stay on Docker Hub. No TLS pin.
- 2026-12-11: Agents are gated by `.guard/guard.py` in Claude, Codex and Copilot, with GitHub branch protection as the backstop.
- 2026-12-11: We do not add Co-Authored-By trailers or "Generated with" footers, because the course rules forbid multi-line commits.
- 2026-12-11: Expert advice kept only from people with a track record. Where it conflicted with our rules (15-line functions, few comments), we kept ours.
- 2026-12-11: Pull requests merge by merge commit only, with a one-line message, so history and who merged are kept. Squash and rebase merges are off. Sources: the course's [git and GitHub notes](https://knowledge.kitchen/content/courses/software-engineering/notes/git-and-github/) prefer merge over rebase to keep the full history, and the gitlogstats `merges` column credits whoever made the merge commit. main needs one approval from someone other than the author.
