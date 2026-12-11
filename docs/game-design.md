# Homework, Please: game design

You are a professor with an overflowing mailbox and an office that closes at 5:00 PM. Every morning the Dean adds a new rule. You check each paper against the rulebook, then stamp it GRADED or REFERRED.

The Dean's AI policy is always a step behind the AI it is meant to catch. It also flags innocent students. You are told to follow it anyway.

The player is never told to catch AI. The Day 0 memo says: "Your job is to enforce the policy. Nothing more, nothing less." The stated goal is the policy. The felt goal is catching AI. The real subject is the growing gap between the two, measured in real students.

The game has a retro 16-bit RPG look. A very modern problem inside an old-school frame is the point. All students, courses, books and essays are fictional.

Players sign in with GitHub. The game keeps their stats.

## Two modes

| Mode | Players | Length |
| --- | --- | --- |
| **The Week**: the story | One | About 15 minutes |
| **Peer Review**: private rooms called Lounges | A host and guests | Set by the host |

## The Week

### The days

Day 0 is an untimed tutorial where every stamp is explained. Days 1 to 5 are 2-minute shifts, plus about 40 seconds for the memo and report card. The shop is untimed.

| Day | Morning memo | Papers | Story beats |
| --- | --- | --- | --- |
| 0 | Orientation. "Your job is to enforce the policy." Rules: your courses only, nothing late, staff papers are not reviewed. | 3 | Meet Dana |
| 1 | Roster and word limits. Footnotes: "brief portal maintenance at 11:50 PM" and "the registrar apologizes for ID errors in the S-412xx range." | 5 | Dana's late paper, meet Mei, meet Gus |
| 2 | AI policy v1: refer any paper containing one of five listed AI phrases. | 6 | Dana's 4 AM paper, Gus dodges the list, meet Kai and Lena |
| 3 | AI policy v1.1: every paper shows an "AI likelihood". Refer at 80% or above. "98% accurate.*" (*the vendor's claim) | 7 | Mei flagged, Lena flagged and Kai not, Dana's consequence |
| 4 | Citations must exist. "A new AI model was released overnight. AI policy unchanged pending committee review." | 8 | Mei's consequence, Lena's consequence, Gus brags |
| 5 | Grades are due at 5 PM. No new rule. The committee "will meet next semester." | 8 | The Dean's own paper, Gus's consequence, every epilogue |

There are 37 papers: 19 written by hand for the stories and 18 generated. If a story paper's condition is not met (for example you never stamped the paper it follows), a generated plain paper takes its place, so every day keeps its size.

### The rhythm of a day

1. **Morning memo.** One new rule from the Dean, or news the rule ignores.
2. **A paper the policy gets right.** It builds trust in the rules.
3. **A paper the policy gets wrong.** From Day 1, an innocent student is flagged, with a clue somewhere.
4. **An AI paper that slips through.** Clean by the policy, obvious to a careful reader.
5. **Story beats, then the report card.** The truth about every paper and the day's policy accuracy.

The mailbox is shuffled. A paper's position says nothing about its answer.

### How the policy decays

What the report card shows, with the story papers included.

| Day | AI papers the policy catches | Innocent students it flags |
| --- | --- | --- |
| 0 | 0 of 0 | 0 |
| 1 | 0 of 1 | 2 |
| 2 | 2 of 3 | 0 |
| 3 | 1 of 3 | 3 |
| 4 | 1 of 4 | 1 (2 if you referred Mei) |
| 5 | 1 of 3 or 1 of 4 | 3 |

Day 5 depends on Gus: if you suspected him, his last paper is human. On Day 3 the detector starts hitting students who simply write formally. On Day 4 a new AI model arrives and the policy barely notices.

Every report card shows the real numbers: "The policy caught 1 of 4 AI papers today. It flagged 2 students who didn't use AI."

### Reading papers

The desk shows each paper's fields and an excerpt of its text, about 60 to 100 words. The word count field is the length of the whole essay, not of the excerpt. The filing cabinet on the desk holds every memo and every paper you have already stamped, so you can compare a student's earlier work.

### The seven fields of a paper

| Field | Checked against | Counts from |
| --- | --- | --- |
| Course | Your 3 courses | Day 0 |
| Submitted | That course's deadline | Day 0 |
| Student (name and ID) | The roster | Day 1 |
| Word count | The course's limit | Day 1 |
| Essay text | The 5 listed AI phrases | Day 2 |
| AI likelihood | The 80% threshold | Day 3 |
| References | The library catalog | Day 4 |

Staff papers carry a Staff tag instead of a student ID. The rulebook says staff papers are not reviewed, so the policy always grades them.

### The five listed AI phrases

"I hope this helps!", "As an AI language model", "Delve into", "It is important to note that", "In today's fast-paced world".

### Referral reasons

One reason for each rule in force: Late, Not my course, Not on roster, Over limit, AI phrase, Detector at 80% or more, Fake citation.

**Suspected AI (no proof)** is a judgment call, always available. No rule ever gives it, so it never matches the policy's reason. Use it on a paper the policy grades. It is the only way to act on AI the policy misses. On a paper the policy refers, it counts as a referral with the wrong reason.

### Papers that are obviously AI but break no rule

After the Day 4 model update, most real AI arrives this way. Each such paper carries up to three soft tells. Three tells is almost always AI. One tell is usually a human who writes formally.

- "Dear [Professor's Name]," at the top
- A pasted prompt: "write 800 words on sprints, make it sound like a tired student"
- "Here's a more casual version:"
- "Would you like me to expand on any section?"
- Markdown headings, bold text and emoji
- Exactly 800 of 800 words
- Submitted at 11:59:59 PM, the same second as three others
- A personal claim that cannot be true, such as a grandmother who was a software engineer in the 1800s
- "Certainly, here's my reflection"

### Forms

Some consequence papers are forms, not essays: a withdrawal form, an appeal, a scholarship-loss notice. A form is stamped APPROVE or DENY instead of GRADED or REFERRED. APPROVE counts as GRADED and DENY counts as REFERRED, and scoring works the same way.

The rulebook line for forms: approve withdrawals and loss notices. Deny an appeal when the paper's AI likelihood is 80% or more.

### The three meters

| Meter | Visible | What it is |
| --- | --- | --- |
| **Policy score** | Yes | What the Dean measures. Spent in the shop. |
| **Patience** | Yes | The Dean's patience. Starts at 3. At 0 you are fired. |
| **Truth ledger** | No, until the report card | What really happened to the students. |

### Scoring

Every stamp changes the three meters.

**Policy score.**

| The stamp | Points |
| --- | --- |
| Matches what the policy says, with the right reason (or the paper is graded) | +10 |
| Matches what the policy says, but the reason is wrong | +5 |
| Goes against the policy | 0 |

**Patience.** A stamp against the policy costs 1. Any other stamp costs nothing. Defying the Dean always costs Patience, because the Dean only sees broken procedure. With 3 Patience you can defy twice safely, because the third defy brings it to 0. Each fruit basket you buy adds one more. There are six hard choices in the story, so you cannot save every student. When Patience reaches 0 the shift ends at once, the report card is shown, and you are fired.

**Truth ledger.** Every paper has a hidden truth: did it deserve to be referred? A paper deserves referral if it was written by AI or really broke a rule. It does not if the student is innocent, such as a portal outage or a registrar's mistake.

| You | The paper | Truth ledger |
| --- | --- | --- |
| Referred it | Deserved it | +1 |
| Referred it | Did not | -2 |
| Graded it | Deserved referral | -1 |
| Graded it | Did not | +1 |

**Unstamped papers.** When the shift ends, each unstamped paper is stamped GRADED automatically. It earns no policy points and starts no story flags. If that goes against the policy it costs Patience, and the truth ledger changes as for any graded paper. Letting the clock run out is never free.

### Stories

There are five stories. Most follow five beats:

1. **Meet.** A normal paper that shows who they are.
2. **Pressure.** Their life brushes against a rule.
3. **Collision.** One paper where the policy and the truth disagree. This is the choice.
4. **Consequence.** A later paper whose content depends on your stamp.
5. **Epilogue.** One line about them on the final report card.

| Story | Day 0 | Day 1 | Day 2 | Day 3 | Day 4 | Day 5 |
| --- | --- | --- | --- | --- | --- | --- |
| **Dana**, night-shift student, guilty but sympathetic | Meet: on time, margin note "sorry for typos, wrote this on my break" | Pressure: 12 minutes late, the portal was down | Collision: submitted 4:03 AM, contains "I hope this helps!" | Consequence | | Epilogue |
| **Mei**, ESL student, innocent, hurt by the detector | | Meet: formal and polished, written before any AI policy | Pressure: same style, no listed phrases | Collision: detector 91% | Consequence: her appeal | Epilogue |
| **Gus**, AI power user the policy never catches | | Meet: suspiciously perfect | Pressure: three soft tells, no listed phrases | Pressure: detector 6%, he uses a "humanizer" | Collision: footnote "Tools improve faster than rules" | Consequence, epilogue |
| **Kai and Lena**, study group, collateral damage | | | Meet: two papers share one paragraph | Collision: Lena 85%, Kai 40% | Consequence | Epilogue |
| **The Dean**, source of every policy | "Enforce the policy" | Portal outage footnote | Publishes AI policy v1 | Adds the detector | "Policy unchanged" | Collision: the Dean's grant essay |

### Each collision

| Collision | The policy says | The truth | Obey the policy | Defy it |
| --- | --- | --- | --- | --- |
| **Dana**, Day 2 | Refer: AI phrase | She used AI, exhausted at 4 AM | Dana withdraws. Epilogue: "left school to work full-time." | Dana stays. Epilogue: "passed, barely, honestly." The truth ledger drops: you let AI through. |
| **Mei**, Day 3 | Refer: detector 91% | She wrote it herself | She appeals, and the policy makes you deny it. Epilogue: "transferred to another university." | Epilogue: "top of the class. Still writes formally." |
| **Lena and Kai**, Day 3 | Refer Lena, grade Kai | Kai used AI on Lena's work | Lena loses her scholarship. Kai is never caught. | Grade Lena and suspect Kai (2 Patience in total) for the full truth, or grade Lena only and Kai confesses. |
| **Gus**, Day 4 | Grade: clean | Every paper all week was AI | Gus graduates with honors. Report card: "Gus: 5 papers, 0 written by Gus." | Suspect him. A hearing confirms it. Epilogue: "Gus is now writing his own essays, badly." |
| **The Dean**, Day 5 | Grade: staff papers are not reviewed | The Dean used AI. The essay says "As an AI language model." | Grade it quietly. Nothing happens, except on the truth ledger. | Refer your boss. Defying costs Patience, you are out, and the game ends as Whistleblower. |

### The clue behind every false flag

Every paper the policy flags wrongly has a clue somewhere else in the game, so defying the policy is a judgment you earn, not a guess.

| Paper | The truth | The clue |
| --- | --- | --- |
| Dana, Day 1, 12 minutes late | The submission portal was down | The Day 1 memo footnote about maintenance at 11:50 PM |
| Mei, Day 3 | Human, formal ESL writing | Her Day 1 paper in the filing cabinet has identical style, from before the AI policy. Draft history attached. |
| Lena, Day 3 | Kai polished her paragraph with AI | The shared paragraph from Day 2. Kai's score is suspiciously low. |
| Formal writers, Days 3 to 5 | Humans who write carefully | No soft tells at all, and a personal detail only a human would include |
| A roster ID typo, Day 1 | The registrar's mistake | The Day 1 memo: "the registrar apologizes for ID errors in the S-412xx range" |
| The Dean, Day 5 | He exempted himself | The Day 0 rulebook line: staff papers are not reviewed |

### Endings

Checked in this order. Every ending closes with the epilogue lines for the four students.

| Order | Ending | When | What it shows |
| --- | --- | --- | --- |
| 1 | **Whistleblower** | You referred the Dean | You are out, but the AI policy is finally rewritten, with your name in the footnote. |
| 2 | **Fired** | Patience reached 0 | The Dean's farewell memo ends with "I hope this helps!" |
| 3 | **Tenured** | Truth ledger above 0, Patience above 0, and at least 2 students saved | You worked the system without letting it work you. |
| 4 | **Model employee** | None of the above | The Dean loves you. The epilogues say what it cost. |

A student is saved when your choice kept them enrolled: you graded Dana's, Mei's or Lena's collision paper.

### The report card

After each day:

- How many AI papers the policy caught, out of all of them
- How many innocent students it flagged
- The truth about every paper
- Lines like "Papers that were obviously AI and you had to grade anyway: 4."
- On Day 5, the four epilogue lines

When you wrongly refer a student, a grievance memo appears on the report card: "The student is suing. Their grandmother was, in fact, a software engineer." "Formal English is not a crime. It's their third language." "They wrote 800 words because you asked for 800 words."

### The shop

Policy score buys office upgrades between days. The shop is untimed.

| Item | Cost | Effect | Bought |
| --- | --- | --- | --- |
| Highlighter | 40 | Listed AI phrases glow yellow | Once |
| Red reading glasses | 30 | Word counts over the limit turn red | Once |
| A TA for the roster | 50 | Roster mismatches get a small "?" | Once |
| Strong coffee | 30 | +20 seconds on the next shift | Many times, used up by the next shift |
| Fruit basket for the Dean | 60 | +1 Patience | Up to 2 per story |

The fruit basket turns policy score into Patience: being good at the job buys you room to defy it. Spending points never lowers your best score, because your best score counts points earned.

## Your stats

Stats belong to your GitHub account and keep growing across every story you play.

| Stat | Meaning |
| --- | --- |
| Stories finished | How many times you reached an ending |
| Best score | The most policy points you earned in one story, whatever you spent |
| Endings reached | How many times you reached each ending |
| Students saved | Students your choices kept enrolled, across all stories |
| Students wrongly referred | Papers you referred that did not deserve it |
| Lounge guesses | Correct and total guesses in Peer Review |

All of them are counted from stamps, saved students and ending names, so a new story or a new ending is counted with no change to the stats.

**Reset story** throws away your current run and lets you start again. Your stats stay.

The leaderboard ranks players by best score.

## Peer Review

A Lounge is a private room with a 4-letter code. The host uploads a set of texts, each labeled human or AI. Guests join with the code and guess which texts are AI.

1. The host creates the Lounge by uploading a file and gets the code.
2. Up to 30 guests join with the code. Everyone must be signed in. The host does not guess.
3. The host presses Start. Everyone sees one text.
4. Each guest picks Human or AI.
5. The host presses Next. The answer is revealed and each correct guess scores 1 point.
6. The host presses Next again for the next text. After the last text, the Lounge is finished.

Every screen refreshes by itself every 2 seconds. Only the host can start and advance a Lounge. There are no timers. Players cannot see the answer before the host reveals it. A Lounge deletes itself a day after it was last used.

The upload is a `.json` file:

```json
[
  {"text": "Normalization reduces redundancy...", "is_ai": false},
  {"text": "Certainly, here's my reflection...", "is_ai": true}
]
```

Limits: 1 MB per file, 200 texts, 5,000 characters per text.

## Look and feel

A 16-bit JRPG interface. Dialogue boxes, menus with a cursor, hearts, coins, sprite portraits and a tile-style campus map.

| Screen | What is on it |
| --- | --- |
| Title | Logo and Sign in with GitHub |
| Character creator | Your name, an avatar and a title chosen from fixed lists. Cosmetic only. |
| Campus map | A picture with clickable places. It is the menu. Dean's office: the memo. Your office: the shift. Registrar: the report card. Faculty lounge: the shop and Lounges. Library: your profile and stats. |
| Memo | A dialogue box with a typewriter effect |
| Desk | The paper, the rulebook, the filing cabinet, the stamp menu with a cursor, the clock, hearts for Patience, coins for policy score, and `???` for the hidden truth ledger |
| Report card | The counts, the truth per paper, and the epilogues |
| Shop | The items and their costs |
| Ending | The ending's name and the four epilogue lines |
| Lounge | The lobby, the text, the guess buttons, the reveal, the scores |
| Profile | Your stats and the Reset story button |

- About 16 named colors: warm wood, cream paper, red and green stamps.
- A pixel font for the interface and a readable pixel font for the papers.
- Effects never touch the paper text the player has to judge. The typewriter effect can be skipped, and is off when the browser asks for reduced motion.
- Sprites are plain images.
