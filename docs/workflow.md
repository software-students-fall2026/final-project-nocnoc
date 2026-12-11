# Workflow

How one issue goes from start to merge. Follow the steps in order. Do not skip or reorder them.

- **Supervisor**: the teammate who runs the agent. The supervisor owns the branch and the pull request.
- **Agent**: the AI the supervisor runs. A reviewer who runs their own agent is that agent's supervisor.
- **Reviewer**: a different teammate, never the author.

"Issue" always means a GitHub issue on our repo. Every issue has a number.

One pull request closes exactly one issue and covers only that issue's scope. Its Goal has one `Closes #<number>`. Anything else found on the way becomes a new issue, which the agent tells the supervisor about and the supervisor opens.

## Start

1. **Supervisor** opens the session in the normal repo folder (never a git worktree), runs `git switch main` and `git pull`, and tells the agent the issue number.
2. **Agent** reads the issue with `gh issue view <number>`. Every issue listed under "Needs" in its body must be closed. If one is open, the agent stops and says which.
3. **Agent** creates the branch `<number>-short-name` from `main`, such as `15-shift-and-report`. It then moves that issue's card to In progress, and touches no other card:

    ```bash
    gh project item-edit --project-id PVT_kwDOE64P884Bvhfe --field-id PVTSSF_lADOE64P884BvhfezhthZOA --single-select-option-id 47fc9ee4 --id <item id>
    ```

    Find the item id with `gh project item-list 141 --owner software-students-fall2026 --format json`. The ids above are for our board's Status field, whose In progress option is `47fc9ee4`.
4. **Agent** proposes a plan: the files it will change, the tests it will write, and anything unclear. The **supervisor** approves it, changes it, or rejects it. The agent edits nothing before approval.

## Work

5. **Agent** builds in small steps, with tests. It stops and asks the supervisor when the issue is unclear, when two docs disagree, when the work goes beyond the issue, or when it wants a new package. It never guesses. It adds each real decision to `ai/decisions.md` with the date, who decided, what and the problem it solved, the other options, and why.
6. **Agent** says the work is done only after the tests, `black` and `pylint` pass and it has broken the code on purpose to see a test fail.

## Check

7. **Agent** starts a fresh review subagent and gives it the diff, not its own opinion of it. The subagent looks for bugs, missing tests, broken rules in these docs, leaked secrets and unrequested changes, and edits nothing. Its report is data: the agent checks each finding itself and fixes the real ones.
8. **Agent** gives the supervisor a checklist:
   - one item for each checkbox or criterion in the issue, with the exact command or click that checks it
   - what the review found, and what the agent rejected and why
   - what the agent could not check, such as anything that needs Docker or the live server. The supervisor checks these too, or says in Human verification that they did not.
9. **Supervisor** does every item, reads the diff, and tells the agent what passed and what failed. A failure goes back to step 5. The agent does not go on until the supervisor says every item is checked.

## Commit

10. **Agent** compares its work with `AGENTS.md` and the docs. If a rule is missing, wrong or ignored, it says so in its answer. It does not edit the instructions.
11. **Agent** proposes the commits: which files go in each, and a one-line message for each. The **supervisor** approves, and the agent commits. It stages files by name and never adds `ai/transcripts/`.
12. **Agent** drafts the pull request description from `.github/pull_request_template.md` and stops. It fills in:
    - Goal: what the supervisor asked for, the issue number (`Closes #<number>`), what each part of the change does, what it leaves out, and what a reviewer should check
    - Agents used, including the review subagent and its model
    - Problems found

    It leaves Supervision, Human verification and the Transcripts links for the supervisor (the links exist only after step 13), with a prompt for each, built from what the supervisor reported in step 9. It shows the draft in its answer and writes no file. It does not push, open or edit a pull request.

## Pull request

13. **Supervisor** checks the transcripts for secrets, commits them as `add transcripts`, pushes the branch, and opens the pull request on `software-students-fall2026/final-project-nocnoc` with base `main`. Never the instructor's repo. The supervisor writes Supervision, Human verification and the Transcripts links (commit permalinks to the pushed transcript files), and asks a reviewer in the team chat. The board moves the card to Awaiting review by itself when the pull request links the issue, and to Done when the issue closes.

## Review

14. **Reviewer** reads the diff and runs the tests. They check that its GitHub Actions run passed, that it closes one issue, and that every change belongs to it. If not, they ask for it to be split. They may use their own agent, under their own GitHub login on their own computer. The agent's comments must say they are AI-generated and name the reviewer. The agent may post only with `gh pr comment`. The reviewer posts the review and the approval themselves. The reviewer chooses which findings to pass on.
15. **Reviewer** commits their review transcripts on their own branch, named `review-<pull request number>`, and pushes it. Their branch starts from `main`. They then either ask for specific changes, or approve with a short note on what they checked themselves and links to those transcripts. A bare "looks good" does not count.
16. If changes are asked for, the **supervisor** has the agent move the card back to In progress and make the changes on the same branch, repeating steps 5 to 9 and 11. The supervisor then pushes and asks for another review.

## Merge

17. **Supervisor** merges `main` into the branch on a local machine if `main` has moved, commits and pushes the transcripts again, updates the Transcripts links to the new commit, and tells the reviewer. The repo does not dismiss approvals on a new push, so the approval stands.
18. **Reviewer** merges on the pull request page. A merge commit is the only method allowed, and it has a one-line message. They check it with `git log -1 --format=%B`. Never fix conflicts on the GitHub website. GitHub closes the issue.
19. **Supervisor** runs `git switch main` and `git pull`.

## Course notes

[Conventions](https://knowledge.kitchen/content/courses/software-engineering/conventions/), [GitHub for collaboration](https://knowledge.kitchen/content/courses/software-engineering/notes/github-for-collaboration/) and `instructions-agentic.md`, whose sections on pull request descriptions, reviews and transcripts these steps follow.
