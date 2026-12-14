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

## 2026-12-12: Each service keeps test tools in requirements-dev.txt
Decided by Christina. requirements.txt holds only what the service needs to run, and requirements-dev.txt adds pytest, mongomock, black and pylint. This keeps the Docker images small, and CI installs both. Other option: one requirements.txt, as architecture.md lists, which puts test tools in the image. Chosen for smaller images; #10 (submission-service) should do the same.

## 2026-12-12: All services use Python 3.14
Decided by Christina. The docs say every service and CI must use the same Python version, but they don't name one, and #10 and #12 need to match game-web. I chose 3.14 because it matches my computer, so local tests, CI and the Docker image all run the same version. Other option: 3.12, the newest version mongomock lists, which would mean installing an older Python to test locally. Claude checked that mongomock works on 3.14 before we committed to it. If a teammate can't use 3.14, we can still change it, since it's one line in each Dockerfile at this stage.

## 2026-12-12: The contract keeps only fields a service reads
Decided by Rishi, for #8. `docs/contracts.md` drops `clue` from the answer key, because only a submission-service content test reads it, and adds no `story` field, because the report card's per-story lines can be epilogue lines picked by flags. It adds `grievance`, because the report card shows one for each wrongly referred paper and nothing else held that text. Every key is always present, with `null` or `[]` when it does not apply. The problem: fields with no reader make both services carry and test data nobody uses. Other option: copy every field from the story file into the response. Why: less to build, store and keep in step.

## 2026-12-12: One name for the paper text, and a kind for every paper
Decided by Rishi, for #8. The paper text is `excerpt` in the story file, the response and the run, because the game only ever shows an excerpt; the full essay exists only as `word_count`. Every paper has a `kind` (`essay`, `withdrawal`, `appeal` or `scholarship_loss`) instead of an optional `form`. The problem: `architecture.md` called the same text `text` in one place and `excerpt` in another, and `form` was missing on most papers. Other option: keep both names and map between them. Why: one name per concept, and no branch on a missing key.

## 2026-12-12: In-game times have no time zone
Decided by Rishi, for #8. `submitted` is ISO 8601 with seconds and no offset, such as `2026-12-08T00:11:00`. The problem: the story depends on times like Dana's 4 AM paper, which would change if converted to each player's zone. Other option: UTC converted in the browser, which we keep for real moments such as `shift_ends_at`. Why: the time is part of the story, not a moment in the world.

## 2026-12-12: A staff paper is marked with is_staff
Decided by Rishi, for #8. `is_staff: true` and `student_id: null`. The problem: the docs said staff papers carry a Staff tag but gave it no field. Other options: a magic `student_id` value such as `STAFF`, or no ID at all. Why: a plain yes-or-no field, named by our `is_` rule, and `student_id` stays a game field the roster rule checks.

## 2026-12-12: Referral reason names
Decided by Rishi, for #8. `not_my_course`, `late`, `not_on_roster`, `over_limit`, `ai_phrase`, `detector`, `fake_citation` and `suspected_ai`, following the three names the docs already used. A denied appeal gives `detector`. The problem: the docs named only some reasons. Other option: reuse the rule names as reasons. Why: a reason says what is wrong with the paper, a rule name says what is checked. Whether a denied form should carry a reason at all is left to the team, with scoring (#16).

## 2026-12-12: The Dean's paper sets only referred_dean
Decided by Rishi, for #8. The Dean's paper is the one consequence paper that sets a flag on one stamp only, and its flag keeps the name `referred_dean`. The problem: every other consequence flag is `<name>_graded` or `<name>_referred`, set on both stamps. Other option: rename it `dean_referred` and add `dean_graded`. Why: grading the Dean's paper changes nothing later, so `dean_graded` would have no reader, and the rename would touch the endings docs for no gain.

## 2026-12-12: Agents open pull requests after the supervisor says yes
Decided by Rishi. This replaces "Agents never push or open pull requests" from 2026-12-11. The agent drafts the description, asks the supervisor to write Supervision and Human verification, commits the transcripts after the supervisor's secret check, and opens the pull request once the supervisor says yes to the whole description. Pushing, editing a pull request, merging and approving stay human. The guard asks before every `gh pr create` or `gh pr new` and shows the description in its question. It blocks only a pull request that is not aimed at `main` of `software-students-fall2026/final-project-nocnoc`. The rest is in the agent instructions, not the guard. The problem: supervisors forget the course's details for a description, and the manual steps were slow and easy to get wrong, such as an unlinked transcript. Other options: keep everything manual, let agents push too, or have the guard check the description's content. Why: the agent remembers the rules, the supervisor still writes and approves the parts that are theirs, and a guard that checks content blocks good descriptions by mistake. The course allows agents to open pull requests.

## 2026-12-12: One session, one issue, one pull request
Decided by Rishi. A session works on one issue and its transcripts go with that issue's pull request. A review done inside an issue's session goes with that issue's pull request. A review in its own session still goes on `review-<pull request number>`. The problem: a review done inside the #8 session left a full copy of the session on an extra `review-46` branch, with nothing new in it. Other option: always make a review branch. Why: fewer branches, and the transcript already travels with the pull request the session produced.

## 2026-12-12: Process changes ride in #8
Decided by Rishi. The pull request process changes above go in the #8 branch, outside its issue. The problem: teammates are starting their issues now, and should follow the new process from the start. Other option: a separate issue and pull request, which would land after others began. Why: speed, and the supervisor wrote the original process. The Goal of #8 says so.

## 2026-12-13: Several issues in one pull request when the supervisor asks
Decided by Rishi. This replaces "One session, one issue, one pull request" from 2026-12-12 for the number of issues, and keeps its rule for review transcripts. A pull request closes one issue, or several when the supervisor asks, with one `Closes #<number>` line for each. The supervisor names the main issue first and the branch takes its number, and one session works on the whole pull request. The problem: some issues are so small or so linked, like the skeleton stage, that one pull request each means extra branches, reviews and transcript rounds. Other options: keep one issue per pull request, or allow it only for issues that depend on each other. Why: the supervisor knows when issues belong together, and the reviewer still checks that every change belongs to an issue the pull request closes.

## 2026-12-13: Transcripts are always committed, never cleaned up
Decided by Rishi. The course's hook saves every running session after each reply, under whatever branch is checked out, so each finished ticket leaves a transcript change behind and other open sessions get saved on the wrong branch. On #48 two such transcripts were deleted and then rebuilt with the course's script. Now leftovers are committed, never deleted or stashed, and the workflow has a feature flow and a review flow that both end every session with a human hand-in: close the session, then commit and push its transcripts before the merge. After the merge, the author opens a pull request from the reviewer's `review-<number>` branch, so review transcripts land in main too. This replaces the 2026-12-12 rule that a review done inside an issue's session goes with that issue's pull request: a review now always has its own session, because one session works on one pull request and the hand-in would close the issue session partway through. The guard also allows read-only checks it used to block. Other options: deleting stray transcripts, which the course forbids, or leaving them uncommitted, which loses their credit. Fixed in #48 together with #10, so Jason's review findings close in the same pull request.

## 2026-12-13: The styling assignee may update the design docs
Decided by the group. TirpitzS128, who works on the styling issues (#18 and #53), may change the look in `docs/game-design.md` and `docs/architecture.md` in the same pull request as those issues, and says so in its Goal. The problem: the new look contradicts the docs, and a separate pull request for the docs would hold up the styling. Other option: a docs-only pull request first. Why: the look is one decision, and the reviewer sees the docs and the code that follow them together.

## 2026-12-13: An office desk with an XP Classic computer, instead of the 16-bit look
Decided by TirpitzS128 (#53). The game is an office desk with a monitor showing a plain blue desktop in the style of the Windows XP Classic theme: grey windows, navy title bars and bevelled buttons. The player picks a paper from the inbox on the monitor, the printer prints it, and the player stamps the printout. The campus map is the desktop, with an icon for each place. The computer uses the system's Tahoma-style font through `Tahoma, Verdana, "DejaVu Sans", sans-serif`, because Tahoma is Microsoft's and may not be shipped. The papers use Courier Prime 5.3.1 from Fontsource (latin, weight 400, woff2, OFL 1.1 with its license beside it). The palette has 18 colors named for what they are, keeping cream paper and red and green stamps. htmx is 2.0.11, the newest 2.0 release. Each vendored file came from its npm tarball after the registry's checksum matched. The problem: the 16-bit look was less immersive than the office the player works in, as #53 says, and the stamp needed to stay a physical act. Other options: the 16-bit JRPG look with Press Start 2P and VT323, the XP Luna theme, a campus picture in an image-viewer window, or VT323 or a system serif for the papers. Why: the policy lives on the computer and the judgment happens on paper, which is the game's point; Classic needs no images, so the CSP and plain CSS are enough; and Courier Prime stays readable over long excerpts and looks like a paper someone handed in. No Microsoft assets are used: no wallpaper, logo, icons, sounds or fonts.

## 2026-12-13: The error box clears after a success, and named colors are left to reviewers
Decided by TirpitzS128 (#18), after review feedback on #54. `game.js` shows the error box on `htmx:responseError` and `htmx:sendError`, and hides it on `htmx:afterRequest` only when the request succeeded. The colors test catches hex, `rgb()` and `hsl()` colors and undefined variables, and the docs say a reviewer checks for named colors. The problem: an old error stayed on screen after later successes, a lost connection showed nothing, and the docs promised more than the colors test checked. Other options: clear the box before every request, which makes it flicker every 2 seconds on screens that poll while the server is down; or list all 148 CSS color names in the test. Why: clearing only on success keeps an error visible until things work again, and a short honest rule beats a long list that is easy to get wrong.

## 2026-12-14: How the rules read a paper
Decided by Matthew (23matthewc), for #15. A staff paper is graded before anything else, even when it is a form. `on_time` refers only a paper submitted strictly after the deadline. `ai_phrase` matches the listed phrases anywhere in the excerpt, ignoring case. `real_citations` checks each reference against that course's own library. `form_rule` applies to every form, whatever `rules_in_force` lists, since forms arrive only from Day 3. The rules read the courses, roster and phrases from a plain `context` dict, because the content loader (#14) is not merged yet. The problem: the docs leave these cases open. Other options: run `form_rule` on staff forms, count a paper at the deadline as late, match phrases with exact case, check citations against one shared catalog, or wait for #14. Why: the docs say a staff paper is always graded, the rulebook says "after the course deadline", the phrase list mixes capitals with lowercase so exact case would miss real hits, the contract says references are checked against the course library, and plain data keeps the rules testable now and lets #17 pass in the loaded content.

## 2026-12-14: An automatic stamp is marked on the stamp
Decided by Jason, for #16. When the shift ends, each unstamped paper gets `your_stamp: {decision: graded, is_automatic: true}`. A stamp the player makes has no `is_automatic` key. `policy_points` gives 0 for an automatic stamp. `patience_change` and `truth_change` treat it like any graded stamp. The problem: the docs say an automatic stamp earns no points but never say how scoring can tell it apart. Other option: a keyword argument, `policy_points(stamp, policy_says, is_automatic=False)`, which leaves the stored stamp unchanged. Why: scoring reads only the stamp and the answer key, as `architecture.md` says, and the stored stamp still shows later that the player did not choose it.

## 2026-12-14: A referral carries no reason
Decided by Jason, with the group's permission, for #16. This replaces `suspected_ai` and the question "whether a denied form should carry a reason" in "Referral reason names" from 2026-12-12. The player's REFERRED or DENY stamp is `{decision: referred}`, with no reason. It matches the policy whenever `policy_says` is `referred`, so a matching stamp scores 10 and the 5-point "wrong reason" row is gone. Suspecting AI with no proof is now simply referring a paper the policy grades. `policy_says` keeps its reason, so the shared JSON shape and both fixtures do not change. The problem: #8 left open whether a denied form carries a reason, and REFERRED and DENY should work the same way. Other options: keep reasons on every referral, or drop them only for DENY. Why: to keep the feel of Papers Please, which the game is modeled on. With no reason on the stamp, the player keeps doubting their own calls and has to work out which rules to stick to.

## 2026-12-14: Accounts with a username and password, instead of GitHub sign-in
Decided by Rishi, with the team's sign-off, for #19. Players make an account with a username and a password, hashed with werkzeug's scrypt. The player is keyed on `username`, which replaces `github_id` and `github_login` everywhere, including the Lounge's `host_username`. The problem: GitHub sign-in needed an OAuth app for production and another for each person who runs the game locally, plus two more secrets, and that setup was more than this project needs. Other options: keep GitHub sign-in, which was already built and tested, or a dev-only sign-in beside it. Why: the team chose the simpler setup. Accepted risks: there is no password reset or change, because the game has no email, and no limit on wrong passwords. The same answer and the same work for a wrong password and an unknown username keep the sign-in form from revealing which usernames exist. The register form still says when a name is taken. What later issues rely on, such as the player's shape and that every route needs sign-in, is listed in "Building on sign-in" in `architecture.md`, and each part has a test. Whoever changes one updates the test and the docs in the same pull request. Why: sign-in is the base of every later stage, and a test catches a broken assumption that a reader would miss.

## 2026-12-14: The players index is created at registration, not at startup
Decided by Rishi, for #19. The unique index on `username` is created just before a player is saved. The problem: the docs said to create indexes at startup, but then the app cannot start, and `/health` cannot report the problem, while MongoDB is down. Other options: create it at startup and let gunicorn restart until MongoDB answers, or catch the error at startup and risk never creating it. Why: `create_index` does nothing when the index exists, the index still enforces uniqueness, and `/health` keeps working. The Lounge indexes (#39) may follow the same pattern.

## 2026-12-14: No dev cookie config, and the database is named homework
Decided by Rishi, for #19. The session cookie is always `Secure`. The problem: the docs mentioned a dev config with no way to switch it on. Other option: an environment variable that turns `Secure` off locally. Why: Chrome and Firefox accept `Secure` cookies on `http://localhost`, and one fewer setting cannot be left on in production by mistake. The database is named `homework` in `app/login.py`, because the docs did not name it. The MongoDB init script (#23) must give the app user rights on `homework`.

## 2026-12-14: Sessions are checked against the database, and other websites cannot post
Decided by Rishi, for #19, after a review found two gaps. Each player has a random `session_token`, kept in the player and the signed cookie. `login_required` checks the pair on every request, and sign-out replaces the token. Every `POST` is refused when `Sec-Fetch-Site` says another site sent it or `Origin` is not ours, and error pages use the game window. The problem: Flask's cookie cannot be taken back, so a copied cookie worked for 7 days after sign-out, and a cookie from before a database reset opened the account of whoever registered the same name next. Another site could also sign a visitor in to its own account, because `/login` and `/register` need no cookie. Other options: record both as accepted risks; server-side sessions with a new package; CSRF tokens in every form with Flask-WTF. Why: both fixes need no new package and no change to any form, the check covers every later `POST` including htmx, and one indexed read per request is cheap. Signing in keeps the token, so two devices can stay signed in, and sign-out ends both.

## 2026-12-14: A Lounge stores each guest's guesses, and counts the score from them
Decided by Rishi, for #39, #40 and #41. Each guest in a Lounge is `{username, guesses}`, where `guesses` maps a text number to `human` or `ai`. The score is counted from the guesses and the texts already revealed whenever a view is drawn, and `lounge_guesses.total` counts the guesses a guest actually made. This replaces `score` and `guess_this_round` in the Lounge in `architecture.md`. The problem: writing the scores at the reveal means reading the Lounge, adding up in Python and writing the players back, so a guess sent in the same moment is lost; and the docs did not say what "total" counts. Other options: keep `score` and `guess_this_round` and accept the rare lost guess, or count `total` as the number of texts shown. Why: a stored score is data that can be worked out, the reveal becomes one phase change, and a guest who sat out a text is not counted as wrong.

## 2026-12-14: The Lounge indexes are created when a Lounge is saved
Decided by Rishi, for #39. The unique index on `code` and the TTL index on `delete_after` are created just before a Lounge is inserted, as the players index is. The problem: `docs/library-rules.md` says to create them at startup, which would stop the app from starting, and `/health` from answering, while MongoDB is down. Other option: create them at startup, as that file says. Why: the same reason as the players index on 2026-12-14. `docs/library-rules.md` still says "at startup" and needs a person to change it.

## 2026-12-14: Guests may join until a Lounge finishes, and every change keeps it alive a day
Decided by Rishi, for #40 and #41. A guest may join in any phase but `finished`; a late guest has fewer guesses. Joining, starting, Next and a guess each set `delete_after` to one day later. The problem: the docs do not say whether a guest may join after Start, and "a day after it was last used" needs something to count as use. Other options: join only in the lobby, or set `delete_after` once at creation. Why: a friend who arrives late can still play, and a long game is never deleted while people are in it.

## 2026-12-14: A Lounge screen is redrawn only when it changes
Decided by Rishi, for #40. Each Lounge view carries a short fingerprint of what it shows, and htmx sends it back when it polls. When the view is the same, the server answers 204 and htmx swaps nothing. The problem: in a browser test, swapping the screen every 2 seconds replaced the Human and AI buttons under the guest's click, so the guess was lost, and it would also reset the keyboard focus. Other options: move the buttons outside the part that polls, or vendor htmx's idiomorph extension, which swaps only what changed. Why: it needs no new file or package, and an unchanged screen costs one small request.
