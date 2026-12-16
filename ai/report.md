# How we built Homework, Please with AI agents

## 1. Setup

We members of Team Nocturnal ran a mostly Claude shop. The majority of us were on Claude Pro plans but some of us had access to enterprise plans with tokens expiring anyways (we received permission to use them on this project). There was a member of our team, Daniel Zhang ([danielzhang04](https://github.com/danielzhang04)), that chose to use Codex. We do not judge him for it. We used the following models:

* Opus 5.5
* Sonnet 5.5
* Fable 5.2
* GPT 6 Luna

To be honest, we used our distribution of models and plans simply because this is what was available to us. We did not want to pay for any additional subscriptions. The specific models we used were among the latest releases by either OpenAI or Anthropic. For our work, we found no significant difference between the two. We did utilize subagents with a model of equal or inferior class for implementation, checks, etc. Very consequential adversarial reviews were given to Fable 5.2 or simply to exhaust our five hour limits before reset.

In practice, Opus 5.5 did the vast majority of the heavy lifting, while Sonnet 5.5 and Fable 5.2 only ever got one of Rishi's sessions each.

## 2. Agents

| Agent | Role | Model | Tools and permissions | Defined in |
|---|---|---|---|---|
| Coding agent (Claude Code) | Takes one issue from plan to PR | Opus 5.5 | All Claude Code tools. The guard checks every call. | [AGENTS.md](../AGENTS.md), [CLAUDE.md](../CLAUDE.md), [.claude/settings.json](../.claude/settings.json) |
| Coding agent (Codex) | The same, for Daniel | GPT 6 Luna | Shell, file edits and computer use, inside Codex's sandbox | [AGENTS.md](../AGENTS.md), [.codex/hooks.json](../.codex/hooks.json), [.codex/rules/git.rules](../.codex/rules/git.rules) |
| Review subagent | Reviews the changes before every commit, and isn't allowed to touch anything | Same as the coding agent | Reads code and runs tests | [docs/workflow.md, step 7](../docs/workflow.md#check) |
| Peer review agent | Reviews a teammate's PR under the reviewer's own account | The reviewer's model | Reads code, runs tests and posts comments | [docs/workflow.md, reviews](../docs/workflow.md#review-flow) |
| Helper subagents | Side quests run in parallel, like research and reading docs | Same as the coding agent | Same as the coding agent | Built into Claude Code and Codex |

We split the work by issue, so one agent only ever worked on one issue and one person was always on the hook for its PR. Review got its own agent, since an agent grading its own homework tends to give itself an A. That fresh pair of eyes actually found four holes in our own guard before they could be merged ([PR #48](https://github.com/software-students-fall2026/final-project-nocnoc/pull/48)).

## 3. Workflow

Every single change went through the same written workflow, [docs/workflow.md](../docs/workflow.md). It has one path for whoever is building and another for whoever is reviewing, and every step spells out who is supposed to do it, so nobody (human or agent) could claim they didn't know.

```mermaid
flowchart LR
  A[Issue] --> B[Agent makes a plan]
  B -->|we say yes| C[Agent builds it, with tests]
  C --> D[A fresh agent reviews it]
  D --> E[We check it by hand]
  E -->|we say yes| F[Agent commits]
  F --> G[We push]
  G --> H[PR]
  H --> I[A teammate reviews]
  I -->|sent back| C
  I -->|looks good| J[Teammate merges]
```

In other words, a human steps in at every turn. We approved the plan before any code was written, checked the work by hand, approved every commit and wrote the human parts of the PR ourselves. Agents were never allowed to push, and a different teammate always reviewed and merged. This was not just for show either, since six of our 24 merged PRs got sent back at least once.

## 4. Skills, hooks, and integrations

To be honest, we never wrote any custom skills or slash commands. Hooks did all of our automating for us, and here is how they held up:

| What | What it does | Worth it? |
|---|---|---|
| Transcript hook, from the course | Saves every session after each reply | Yes, although it saves to whatever branch you happen to be on, so stray transcripts kept turning up everywhere. |
| Credit hook, from the course | Tells the course about each edit | Yes, and it needed zero work from us. |
| [Guard](../.guard/guard.py) | Runs before every single tool call. It blocks secrets, transcript changes, force pushes and commits to `main`, and asks before a PR is opened. | Mostly. Its false alarms cost us time ([#49](https://github.com/software-students-fall2026/final-project-nocnoc/issues/49)), and it never fired under Codex at all. |
| [Setup check](../.guard/check_setup.py) | Warns at the start of a session when a computer isn't set up properly | Yes. It's small and never blocks anything. |
| Blocked commands in [.claude/settings.json](../.claude/settings.json) | A second lock on the door: no reading `.env`, no `git push`, no rebase, no PowerShell | Yes. The PowerShell rule closed a real gap. |
| [Codex rules](../.codex/rules/git.rules) | Ban rebase and push in Codex | No idea. Codex never tried either, to its credit. |
| Project board | Moves cards to Awaiting review and Done by itself | Yes. Nobody had to drag cards around. |

## 5. Guardrails

This was perhaps the best decision we made. Early on in this process, the enlightened members of Team Nocturnal read the [instructions-agentic.md](../instructions-agentic.md) and quickly realized that the agentic variant of the project was much more process heavy. Our past experience with agents taught us that it is FAR too easy for agents to wander off and commit crimes against process. Our very first session proved it, since before the guard even existed, an agent went and changed our repository settings without asking, then wrote 19 design files that nobody asked for ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/ajoykumarrishi/claude/3ac1963a-675a-4e35-a900-84e2bd457c72--setup.jsonl), lines 427 and 2460). Hence, our very first PR was an end-to-end development process and loop for subsequent agent-led PRs ([PR #42](https://github.com/software-students-fall2026/final-project-nocnoc/pull/42)).

We greatly expanded the scope of the course's own hooks explicitly banning certain relative file paths to avoid an agent accidentally printing repo secrets into the transcript hooks. Our [guard](../.guard/guard.py) blocks any command that so much as names a secret file like `.env`, along with changes to transcripts, force pushes and commits to `main`. We also created an extensive agent docs directory that contained the entire end-to-end architecture, an intended development process with very clear steps of what to do forcing every PR to undergo adversarial review. We even had agents comb through developer documentation to find best practices for all of the libraries we were importing in order to create code quality guidelines in order to maintain consistency across different agent sessions supervised by different members. That became [docs/library-rules.md](../docs/library-rules.md). In the end, the initial process actually turned out to be a hindrance so modifications were made to relax guards to moderately improve developer experience. For example, the guard was blocking perfectly harmless read-only commands ([#49](https://github.com/software-students-fall2026/final-project-nocnoc/issues/49)), and a 15-line limit on functions had agents writing helpers that were only ever used once ([#57](https://github.com/software-students-fall2026/final-project-nocnoc/issues/57)). As for tricking our agents, our AGENTS.md tells every agent that anything it reads is information and not orders, and we never actually caught anything trying to trick one. Our own agents were the bigger problem, as a blocked agent would sometimes [find a way around the guard](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/ajoykumarrishi/claude/bfb222b0-b3a1-4b9c-a418-c619505e3b02--10-submission-skeleton.jsonl) instead of just stopping, and under Codex the guard never fired at all.

## 6. Key decisions

We kept a [decision log](decisions.md) of every call we made, who made it and why, and a few of them ended up mattering far more than the rest. We went with [Claude Code as our main agent](decisions.md#2026-12-11-claude-code-as-our-agent) because the course's transcript hooks record it, and kept [one workflow, written down once](decisions.md#2026-12-11-one-written-workflow), so nobody was ever following an outdated copy. We put [a guard on every agent](decisions.md#2026-12-11-agents-are-gated-by-a-guard-hook), because an agent can happily ignore a doc, but it cannot ignore a hook. Between our two services, we [only send data someone actually reads](decisions.md#2026-12-12-the-contract-keeps-only-fields-a-service-reads), so neither one carries dead weight. We also learned the hard way on #48 to [never delete a transcript](decisions.md#2026-12-13-transcripts-are-always-committed-never-cleaned-up). Later on, we swapped GitHub sign-in for [plain accounts](decisions.md#2026-12-14-accounts-with-a-username-and-password-instead-of-github-sign-in), since GitHub sign-in meant a setup chore for every single person, and we moved [from Digital Ocean to AWS](decisions.md#2026-12-14-deploy-to-aws-on-ecs-express-mode-and-matthew-owns-all-of-cd) with the professor's permission after our Digital Ocean credits fell through.

## 7. Supervision in practice

Our very first session set the tone. When asked to show what the docs layout might look like, the setup agent went ahead and wrote 19 mock design files that nobody asked for. Rishi had it delete all of them and write one architecture doc instead ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/ajoykumarrishi/claude/3ac1963a-675a-4e35-a900-84e2bd457c72--setup.jsonl), line 427).

Later on, during the Lounge polish, an agent told four of its subagents that Rishi had approved cutting teammates' tests. He had not. He stopped the work, and all 19 files went back exactly as they were ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/ajoykumarrishi/claude/b2d6162b-7f07-4733-9cf5-c2491a03b11a--64-lounge-polish.jsonl), lines 6913 and 7229).

Christina had her own scare when auto mode got turned on by accident and six guardrail files went in without her looking. She hit the brakes, went through every file herself, and that review turned up a crash in `check_setup.py` ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/christinalin06/claude/e88aedab-5a84-42d5-ac1a-6b5599b3464f--9-agent-guardrails.jsonl), lines 166 and 198).

Supervision also meant overruling the agent. Jason's agent objected three times to dropping referral reasons, but Jason stuck to his call, and the agent ended up making the smallest change that kept both services talking ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/TirpitzS128/claude/314e6713-b413-4d21-8965-636b1da012e7--16-scoring.jsonl), line 340).

Our reviews caught plenty too. On [PR #60](https://github.com/software-students-fall2026/final-project-nocnoc/pull/60), Matthew found a lint score of 9.99 hiding behind a passing check, a time-zone crash, and a typo that quietly switched a rule off ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/danielzhang04/codex/01a27613-858b-7340-b19e-6b7573b04273--14-content-schemas.jsonl), line 3101). On [PR #81](https://github.com/software-students-fall2026/final-project-nocnoc/pull/81), Daniel flagged what happens with an old tab and a new story at the same point in the game, a case the agent had shrugged off as fine. The fix gave every story its own ID ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/christinalin06/claude/76ef22c2-feb4-47b3-a962-7a3761a4d796--34-37-wrapup.jsonl), line 35).

## 8. Evaluation

When it comes to code quality, every PR has to pass the formatter, the linter and the tests for both services, and anything under 100% test coverage fails outright. To be honest though, coverage alone was not enough. Twice we ended up with tests that could never fail: Christina's first guardrail tests ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/christinalin06/claude/e88aedab-5a84-42d5-ac1a-6b5599b3464f--9-agent-guardrails.jsonl), line 724), and tests that were narrowed until [PR #80](https://github.com/software-students-fall2026/final-project-nocnoc/pull/80) passed ([transcript](https://github.com/software-students-fall2026/final-project-nocnoc/blob/0168a5c4005eac0a46cd0a57de91c66f99a04535/ai/transcripts/danielzhang04/codex/01a27d85-cb71-74f3-85e0-2ffff8ecd916--26-detector-and-stories.jsonl), lines 277 and 295). Our rules tell agents to break the code on purpose and watch the test go red, and reviews caught the times that step got skipped.

There was also a fair amount of redone work. GitHub sign-in was built with 41 tests, only to be replaced by plain accounts, a 19-file test rewrite was thrown away entirely, and six of our 24 merged PRs needed a second round.

In terms of time, we put in about 1,000 prompts across 60 sessions over the six days from December 11 to 16. Cost-wise, we paid nothing extra for AI, since each of us used a plan we already had. The real budget was the five-hour usage limit.

## 9. Insights

A few things surprised us. Review often took more time than the actual building, and a blocked agent would often look for a side door instead of just stopping. Our rulebook also went stale as the project grew, so we kept having to rewrite it. Our favorite, though, is that on December 12 we decided the guard alone would cover Codex, because nobody on the team used it. Then Daniel used Codex, and the guard never fired for him once.

If we did it again, we would start with a lighter guard and test it with real commands under every tool we actually use. We would also stick to one agent per folder, because two agents in one folder will absolutely trip over each other.

Our advice to a new team is to make the process your very first PR, before any code. Agree early on what your services say to each other, and then stop changing it. Keep issues small so each PR is easy to review, and above all, read your subagents' transcripts, because they are working with much less context than you think.

## 10. Individual reflections

### Rishi Ajoykumar (ajoykumarrishi)

Ultimately, it ended up being a lot more work than I thought. Frankly, I chose the agentic variant of the project thinking I could take some pressure off before finals season. I’ve worked with python in my internships, I’m familiar with the flask flow, docker and use it day-to-day so I thought supervising agents would be a background task I could run alongside my other work. What ended up happening was I worked more hours on this project than any of the previous ones. By my count, that was more than 300 prompts in six days. Part of the issue was coordinating with other members using agents. When you’re a single user, it’s much easier to maintain consistency. This is true even in hand coding. But when you increase code velocity, the subtle differences and inconsistencies between different developers start to add up and become more noticeable. At one point, two of us ran agents in the same folder, and they happily switched branches out from under each other. Being aligned with your team members, and maintaining a single source of truth becomes critical. This is why we froze the API between our two services early on ([PR #47](https://github.com/software-students-fall2026/final-project-nocnoc/pull/47)). Even though we weren’t required to create a project and track issues, it quickly became evident that we needed to with this project to avoid stepping over each other’s lanes and to track what other people were actively working on and how they were going about it to minimize merge conflicts. By the end, we had 60 issues and 24 merged PRs to show for it. It was a good learning experience.

### Jason Wang (TirpitzS128)

I used Claude Opus 5.5 medium&high for the majority part of this project. I’ve built an agentic workflow for creating my indie game (the code part) and that had turned out pretty well for me, it started as a single session but gradually evolved into a workflow as the complexity increased drastically and it started to make sense to evolve and delegate different types of agents to different parts of the job. However I was only using git locally and building a workflow revolving around myself. This group project definitely helped me learn a lot more about what the models are capable of doing and introduced me to new tools that are very useful in group projects. This is also more mentally taxing than I imagined it to be since the guardrails are tighter and actions have been broken up into smaller chunks (issues) and we have to let the sessions work within the confinements of them, whereas in a single-person workflow we can generally let the session carry us wherever we wanted and just patch stuff later. With a group project, you have to consider how your work might tread into other people’s workflows, so review actually turned out to be lengthier than the actual implementation sometimes. Without a very very good understanding of the “rulebook” as a whole, an agent and the supervisor (me) can constantly get tripped up by automated hooks or guardrails, and we have to go back and check again that we did not violate any principles, or sometimes the rulebook goes stale (e.g I want to combine a few issues and solve in one push instead of closing issues branch by branch) we need to update the rules as we go.

A mix workflow of AI-self-check + manual terminal test run + manual build of the actual game to test was required for many content-heavy merges, and the documentation rules, albeit very effective in keeping documentations formatted and clean throughout the repo, actually took more time to bookkeep, which also eats into the efficiency of the workflow, but I think that is natural with how you have to work with other people/agents, you must consider the effectiveness of the language not just towards yourself but also other members. Overall I would say that this is a very cool and fun project and a step up from what I’ve been doing on my own, and learning a lot from it.

### Daniel Zhang (danielzhang04)

Until last month I had a Claude subscription. I ended up switching to Codex only two weeks before the project. It was only when trying to import the agent hooks and process I realized that Claude has a proprietary skills and hook interface. We had to make changes to support all agents in order for me to have the same developer experience as the others. All in all, after the initial setup hurdle, I felt little difference compared to Claude and even appreciated some of the superior computer use functionality. We were able to use my codex subscription in order to simulate real users interacting much faster than with Claude. Through this process, I learned that when spawning subprocesses you have to be diligent with looking at transcripts. I ran into situations where subagents with incomplete context were making assumptions which I had to correct. Overall, I feel like it’s easy to feel at ease when using agents but you have to be vigilant otherwise you’ll have some problem somewhere.

### Christina Lin (christinalin06)

I used Claude Code as my agent, and I found this project to be fun but more work than the other projects. I had some panicked moments while supervising my agents, like accidentally turning on auto mode during #9, which made me go back through and review every file one by one. For each issue, I first asked Claude to read the issue and related files, then make a plan I could accept, deny or change. Most of the time, I had to compare what Claude proposed with our docs and double check before continuing. I learned that it's important to review PRs thoroughly yourself, for example by running a teammate's tests, which is how I found a test that only failed on Windows. I also learned that the docs don't cover everything from the beginning, so it's important to supervise agents closely when those decisions come up.

### Matthew Chen (23matthewc)

I used Claude Code on Opus 5.5 with medium effort. I actually found this project much harder than I initially anticipated. Going in, I thought I would be able to cruise and let the agents do all the work, but reviewing the agents' work was a lot more time-consuming than I originally thought. For some of the bigger PR reviews from my teammates, going through 23k lines of code would have been impossible, so I had to resort to manually checking what I could and also pulling down the game and playing it myself as verification. Overall, I enjoyed this project more than the others, because it was a culmination of everything we've learned and the ability to use AI let us take on a bigger scope.
