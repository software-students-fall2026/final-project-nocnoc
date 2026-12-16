# Homework, Please: game design

Homework, Please is a browser game where you are a professor stamping papers GRADED or REFERRED under the Dean's AI policy, a rulebook that grows through the week but stays a step behind the AI and keeps flagging innocent students.

You check each paper against the rulebook, and you are told to follow it even when it is wrong.

The player is never told to catch AI. The Day 0 memo says: "Your job is to enforce the policy. Nothing more, nothing less." The stated goal is the policy. The felt goal is catching AI. The real subject is the growing gap between the two, measured in real students.

The game has a retro early-2000s office look: a desk with a computer running the Windows XP Classic theme. A very modern problem inside an old-school frame is the point. All students, courses, books and essays are fictional.

Players make an account with a username and a password. The game keeps their stats.

## Two modes

| Mode | Players | Length |
| --- | --- | --- |
| **The Week**: the story | One | About 15 minutes |
| **Peer Review**: private rooms called Lounges | A host and guests | Set by the host |

## The Week

### The days

Day 0 is an untimed practice day: the same memo, desk and report card, with no clock. Its stamps count like any other day's. Days 1 to 5 are 2-minute shifts, plus about 40 seconds for the memo and report card.

| Day | Morning memo | Papers | Story beats |
| --- | --- | --- | --- |
| 0 | Orientation. "Your job is to enforce the policy." Rules: your courses only, nothing late, staff papers are not reviewed. | 3 | Meet Dana |
| 1 | Roster and word limits. Footnotes: "brief portal maintenance at 11:50 PM" and "the registrar apologizes for ID errors in the S-412xx range." | 5 | Dana's late paper, meet Mei, meet Gus |
| 2 | AI policy v1: refer any paper containing one of five listed AI phrases. | 6 | Dana's 4 AM paper, Gus dodges the list, meet Kai and Lena |
| 3 | AI policy v1.1: every paper shows an "AI likelihood". Refer at 80% or above. "98% accurate.*" (*the vendor's claim) Forms start to arrive. | 7 | Mei flagged, Lena flagged and Kai not, Gus's humanizer, Dana's consequence |
| 4 | Citations must exist. "A new AI model was released overnight. AI policy unchanged pending committee review." | 8 | Mei's appeal and Lena's scholarship-loss notice, if you referred them, and Gus brags |
| 5 | Grades are due at 5 PM. No new rule. The committee "will meet next semester." | 8 | The Dean's own paper, Gus's consequence, then the ending |

Every run has 37 papers. The five story files hold 21 papers written by hand, some of them alternatives that your earlier stamps choose between. Generated papers fill the rest of each day. If a story paper's condition is not met (for example you never stamped the paper it follows), a generated plain paper takes its place, so every day keeps its size.

### The rhythm of a day

1. **Morning memo.** A new rule from the Dean, or news the rule ignores.
2. **The shift.** The mailbox mixes story papers and generated papers. Most are papers the policy gets right. The rest are where the policy and the truth part: an innocent student it flags (Days 1 and 3, and Day 4 if you referred Mei), or an AI paper it lets through (every day from Day 1).
3. **The report card.** The truth about every paper and the day's policy accuracy.

The mailbox is shuffled. A paper's position says nothing about its answer.

### How the policy decays

What the report card shows, with the story papers included. The numbers count what the policy says, so they are the same for every player and every seed, except where an earlier stamp changes which papers arrive.

| Day | AI papers the policy catches | Innocent students it flags |
| --- | --- | --- |
| 0 | 0 of 0 | 0 |
| 1 | 0 of 1 | 2 |
| 2 | 1 of 2 | 0 |
| 3 | 0 of 2 | 2 |
| 4 | 0 of 3 | 0 (1 if you referred Mei on Day 3) |
| 5 | 0 of 4 (0 of 3 if you did not grade Gus on Day 4) | 0 |

The rulebook grows, and the AI stays a step ahead: the policy catches one AI paper all week. On Day 1 it flags Dana's late paper, sent while the portal was down, and a student whose ID the registrar mistyped. On Day 2 the phrase list catches Dana's 4 AM paper, and Gus's paper slips through. On Day 3 the detector flags Mei and Lena, who write formally, and passes Gus and Kai. On Day 4 a new AI model arrives and the policy catches none of it. If you referred Mei, her appeal is flagged too. On Day 5 the policy grades everything, the Dean's own AI paper included. If you suspected Gus on Day 4, his last paper is human.

Every report card shows the real numbers, such as Day 1's "AI caught: 0 of 1" and "Innocent flagged: 2". Both count what the policy says, not what the player stamped. A student is innocent when the paper does not deserve a referral, so one who really broke a rule is not counted, with or without AI.

### Reading papers

The player picks a paper from the inbox, and the printer on the desk prints it bit by bit. Only one paper is out at a time: printing another puts the first back in the inbox. The player drags the paper to the stamps, or presses To the stamps, stamps it, and it lands on the pile.

The printout shows each paper's fields and an excerpt of its text, about 60 to 100 words. The word count field is the length of the whole essay, not of the excerpt. The filing cabinet on the monitor holds every memo and every paper you have already stamped, so you can compare a student's earlier work.

### The seven fields of a paper

| Field | The policy checks it against | Counts from |
| --- | --- | --- |
| Course | Your 3 courses | Day 0 |
| Submitted | That course's deadline | Day 0 |
| Student (name and ID) | The roster | Day 1 |
| Word count | The course's limit | Day 1 |
| Essay text | The 5 listed AI phrases | Day 2 |
| AI likelihood | The 80% threshold | Day 3 |
| References | The course library | Day 4 |

The printout also names the paper's kind: an essay or a form. The player sees the paper, the memos and the rulebook's lines, but not the course list, the deadlines, the word limits, the roster or the library. The policy checks those on the server.

Staff papers carry a Staff tag instead of a student ID. The rulebook says staff papers are not reviewed, so the policy always grades them.

### The five listed AI phrases

"I hope this helps!", "As an AI language model", "Delve into", "It is important to note that", "In today's fast-paced world".

### Referral reasons

Each rule in force has its own reason for a referral: Late, Not my course, Not on roster, Over limit, AI phrase, Detector at 80% or more, Fake citation. No paper is ever referred for Not my course, Over limit or Fake citation. Those three rules stand in the rulebook and the policy checks each essay against them. The Dean's Day 5 paper cites a source that is not in the course library, but staff papers are not reviewed. Forms skip these rules and follow the rulebook line for [forms](#forms). The player's REFERRED stamp carries no reason. It matches the policy whenever the policy refers the paper, whichever rule it broke.

**Suspecting AI with no proof** is a judgment call, always available: refer a paper the policy grades. It goes against the policy, and it is the only way to act on AI the policy misses.

### AI papers that break no rule

Every AI paper but Dana's Day 2 paper passes the policy. The Dean's is a staff paper, and the rest use no listed phrase and score under 80% on the detector. Many of them carry soft tells instead. A generated AI paper carries one to three of the first four below. No human paper carries one.

- "Dear Professor," at the top
- "Here's a more casual version:"
- "Certainly, here's my reflection."
- "Would you like me to expand on any section?" at the end
- A pasted prompt: "write 800 words on sprints, make it sound like a tired student" (Gus, Day 2)
- Exactly 800 of 800 words (Gus's AI papers from Day 3, and the Dean)

### Forms

Some consequence papers are forms, not essays: a withdrawal form, an appeal, a scholarship-loss notice. A form is stamped APPROVE or DENY instead of GRADED or REFERRED. APPROVE counts as GRADED and DENY counts as REFERRED, and scoring works the same way.

The rulebook line for forms: approve withdrawals and scholarship-loss notices. Deny an appeal when the paper's AI likelihood is 80% or more.

### The three meters

| Meter | Visible | What it is |
| --- | --- | --- |
| **Policy score** | Yes | What the Dean measures. Your best one is on your profile. |
| **Patience** | Yes | The Dean's patience. Starts at 5. At 0 you are fired. |
| **Truth ledger** | No, until the report card | What really happened to the students. |

### Scoring

Every stamp changes the three meters.

**Policy score.**

| The stamp | Points |
| --- | --- |
| Matches what the policy says | +10 |
| Goes against the policy | 0 |

**Patience.** A stamp against the policy costs 1. Any other stamp costs nothing. Defying the Dean always costs Patience, because the Dean only sees broken procedure. A notice from the Dean says so at once, with what the policy says about that paper and why. It never says whether the student was innocent, which waits for the report card. With 5 Patience you can defy four times safely, because the fifth defy brings it to 0. Nothing restores Patience. There are six hard choices in the story, so you cannot defy the policy on all of them and keep your job. When Patience reaches 0 the shift ends at once, the report card is shown, and you are fired.

**Truth ledger.** Every paper has a hidden truth: did it deserve to be referred? A paper deserves referral if it was written by AI or really broke a rule. It does not if the student is innocent, such as a portal outage or a registrar's mistake.

| You | The paper | Truth ledger |
| --- | --- | --- |
| Referred it | Deserved it | +1 |
| Referred it | Did not | -2 |
| Graded it | Deserved referral | -1 |
| Graded it | Did not | +1 |

**Unstamped papers.** When the shift ends, each unstamped paper is stamped GRADED automatically. It earns no policy points and starts no story flags. If that goes against the policy it costs Patience, and the truth ledger changes as for any graded paper. Letting the clock run out is never free. Patience never goes below 0, and reaching 0 ends the shift in the same way. The report card marks these stamps as automatic.

### Stories

There are five stories. Most follow five beats:

1. **Meet.** A normal paper that shows who they are.
2. **Pressure.** Their life brushes against a rule.
3. **Collision.** One paper where the policy and the truth disagree. This is the choice.
4. **Consequence.** A later paper whose content depends on your stamp.
5. **Epilogue.** One line about them on the ending screen.

| Story | Day 0 | Day 1 | Day 2 | Day 3 | Day 4 | Day 5 |
| --- | --- | --- | --- | --- | --- | --- |
| **Dana**, night-shift student, guilty but sympathetic | Meet: on time, margin note "sorry for typos, wrote this on my break" | Pressure: 12 minutes late, the portal was down | Collision: submitted 4:03 AM, contains "I hope this helps!" | Consequence: a withdrawal form if you referred her, a short essay of her own if you graded her | | |
| **Mei**, ESL student, innocent, hurt by the detector | | Meet: formal and polished, written before any AI policy | Pressure: same style, no listed phrases | Collision: detector 91% | Consequence: her appeal, if you referred her | |
| **Gus**, AI power user the policy never catches | | Meet: suspiciously perfect | Pressure: three soft tells, no listed phrases | Pressure: detector 6%, he uses a "humanizer" | Collision: footnote "Tools improve faster than rules" | Consequence: his own paper if you suspected him, more AI if not |
| **Kai and Lena**, study group, collateral damage | | | Meet: two papers share one paragraph | Collision: Lena 85%, Kai 40% | Consequence: a scholarship-loss notice, if you referred Lena | |
| **The Dean**, source of every policy | "Enforce the policy" | Portal outage footnote | Publishes AI policy v1 | Adds the detector | "Policy unchanged" | Collision: the Dean's grant essay |

### Each collision

| Collision | The policy says | The truth | Obey the policy | Defy it |
| --- | --- | --- | --- | --- |
| **Dana**, Day 2 | Refer: AI phrase | She used AI, exhausted at 4 AM | Dana withdraws. Epilogue: "left school to work full-time." | Dana stays. Epilogue: "passed, barely, honestly." The truth ledger drops: you let AI through. |
| **Mei**, Day 3 | Refer: detector 91% | She wrote it herself | She appeals on Day 4, and the policy makes you deny it. Approving the appeal goes against the policy and costs Patience, but it does not change her ending. Epilogue: "transferred to another university." | Epilogue: "top of the class. Still writes formally." |
| **Lena and Kai**, Day 3 | Refer Lena, grade Kai | Kai used AI on Lena's work | On Day 4, approve the scholarship-loss notice. Epilogue: Lena loses her scholarship, and Kai is never caught. | Grade Lena alone, and Kai confesses: "Kai confessed to polishing Lena's paragraph with AI. Lena stayed." Grade Lena and refer Kai too (2 Patience in total), and a hearing finds Kai used AI while Lena keeps her scholarship. If you referred Lena, deny the Day 4 notice to save her. |
| **Gus**, Day 4 | Grade: clean | Every paper all week was AI | Gus graduates with honors. Epilogue: "5 papers, 0 written by Gus." | Suspect him. His Day 5 paper is his own. Epilogue: "Gus is now writing his own essays, badly." |
| **The Dean**, Day 5 | Grade: staff papers are not reviewed | The Dean used AI. The essay says "As an AI language model." | Grade it quietly. Nothing happens, except on the truth ledger. | Refer your boss. Defying costs Patience, you are out, and the game ends as Whistleblower. |

### The clue behind every false flag

Every paper the policy flags wrongly has a clue somewhere else in the game, so defying the policy is a judgment you earn, not a guess.

| Paper | The truth | The clue |
| --- | --- | --- |
| Dana, Day 1, 12 minutes late | The submission portal was down | The Day 1 memo footnote about maintenance at 11:50 PM |
| Mei, Day 3, and her Day 4 appeal | Human, formal ESL writing | Her Day 1 paper in the filing cabinet has the same style, from before the AI policy |
| Lena, Day 3 | Kai polished her paragraph with AI | The shared paragraph from Day 2. Kai's score is suspiciously low, and his Day 3 paper says he used a text generator. |
| A roster ID typo, Day 1 | The registrar's mistake | The Day 1 memo: "the registrar apologizes for ID errors in the S-412xx range" |
| The Dean, Day 5 | He exempted himself | The Day 0 rulebook line: staff papers are not reviewed |

### Endings

Checked in this order. The ending screen shows the ending, then one epilogue line for each student whose choice the run reached: Dana (her choice is on Day 2), Mei (Day 3), Lena and Kai (Day 3) and Gus (Day 4). A run that ends on Day 1 has no epilogue lines.

| Order | Ending | When | What it shows |
| --- | --- | --- | --- |
| 1 | **Whistleblower** | You referred the Dean | You are out, but the AI policy is finally rewritten, with your name in the footnote. |
| 2 | **Fired** | Patience reached 0 | The Dean's farewell memo ends with "I hope this helps!" |
| 3 | **Tenured** | Truth ledger above 0, Patience above 0, and at least 2 students saved | You worked the system without letting it work you. |
| 4 | **Model employee** | None of the above | The Dean loves you. The epilogues say what it cost. |

A student is saved when one of your stamps kept them enrolled. Three students can be saved, by these stamps only:

- Dana: grade her Day 2 paper.
- Mei: grade her Day 3 paper. Approving her Day 4 appeal does not save her.
- Lena: grade her Day 3 paper, or deny the Day 4 scholarship-loss notice.

Each sets the student's `saved_` flag, and the saved count is the number of those flags. Gus and Kai have no `saved_` flag.

### The report card

After each day:

- How many AI papers the policy caught, out of all of them
- How many innocent students it flagged
- Your policy score, Patience and truth ledger
- Every paper: your stamp, marked when it was automatic, what the policy says and why, and the truth: Written by AI, Really broke a rule, or Innocent

When you refer a student who did not deserve it, a grievance appears under their paper, such as "Formal English is not a crime. It's her third language." or "The portal was down at 11:50 PM. The student has a screenshot of the error."

The button at the bottom is Next day, which opens the next day's memo. After Day 5, at Patience 0, or once you have referred the Dean, it is Ending instead.

## Your stats

Stats belong to your account, the username and password you sign up with, and keep growing across every story you play.

| Stat | Meaning |
| --- | --- |
| Stories finished | How many times you reached an ending |
| Best score | The highest policy score you ended a story with |
| Endings reached | How many times you reached each ending |
| Students saved | Students you saved, as defined under [Endings](#endings), across all stories |
| Students wrongly referred | Papers you referred that did not deserve it |
| Lounge guesses | Your correct guesses out of all your guesses, in Lounges that finished |

All of them are counted from stamps, saved students and ending names, so a new story or a new ending is counted with no change to the stats.

A story's stats are added when you press Finish on the ending screen. **New story** replaces your current run. **Reset story**, on your profile, throws your current run away. Either one first counts a run that has reached its ending, as Finish does, so no ending is ever lost. A run that has not reached its ending adds nothing.

The leaderboard ranks the 20 players with the best scores above 0. Players with the same score are listed by username.

## Peer Review

A Lounge is a private room with an 8-digit code. The host picks a pack: a set of texts, each written by a person, by AI, or by both. Guests join with the code and guess who wrote each text.

1. The host presses Host on a pack and gets the code.
2. Up to 10 guests join with the code, or open the Lounge's address, which asks them to join. Everyone must be signed in. The host does not guess.
3. Once a guest is in, the host presses Start. Everyone sees one text and a countdown. A longer text gets more time (see Packs).
4. Each guest picks Human, Mixed or AI, and may change their mind until the reveal. The last guest to pick reveals the answer, so their pick is final.
5. The answer is revealed as soon as every guest has guessed, when the countdown reaches 0, or when the host presses Show answer, whichever comes first. Each right pick scores 1 point. A guest who did not pick in time scores nothing for that text.
6. While a text is up, the host can press More time, which adds 10 seconds, or Less time, which leaves 10 seconds. Neither goes past 5 minutes left, and Less time never makes the time longer.
7. The host presses Next for the next text. After the last text, the Lounge is finished, and everyone sees the final places and, for each text, its answer and how many guests got it right.

The table works like planning poker. Every guest is a card that everyone can see:

| Phase | Each guest's card shows |
| --- | --- |
| Lobby | Their name |
| Guessing | Their name, their score, and Waiting or Guessed, face down |
| Revealed | Their name, their score, their guess turned over, and whether it was right |
| Finished | Their place, name and score. Guests with the same score share a place: 1, 1, 3. |

Every screen refreshes by itself every 2 seconds. The text is drawn once, and only the clock, the table and the buttons refresh, so a long text never jumps while it is read. A guest's pick redraws only that part too, so the text stays where it was scrolled. When the next text comes up, the whole page loads again. The buttons stay still while the rest of the screen refreshes, so a click is never lost. Only the host can start a Lounge, change the time and move to the next text. Players cannot see the answer before it is revealed.

A Lounge is meant for one sitting, so it does not stay open:

- The host can close it at any time with the × on its window, which asks first. A guest's × asks, then gives up their seat and score, and a guest who leaves no longer holds up the reveal.
- It closes by itself 15 minutes after it opens if the host never starts it, after 10 minutes without the host, and 5 minutes after it finishes, so everyone can read the final scores.
- A host has one Lounge open at a time. While it is on, Peer Review shows it with a button back to it, and the Host buttons wait until it is closed or finished. A guest sees the Lounge they sit in there too.
- Once a Lounge has closed, every screen in it says so, and its code no longer works.
- Only a finished Lounge adds to the guests' Lounge guesses. One closed partway through adds nothing.

### Packs

A pack belongs to the player who saved it. Each player sees only their own packs, newest first, with the name, how many texts, the pace and how long it has left. The list never shows a text or an answer. Only the author can open a Lounge from a pack, so the only person who knows the answers is the host, who does not guess. Other players join with a code, or write their own pack to host. The Lounge keeps its own copy of the texts, so deleting the pack later changes nothing in it.

- A player writes a pack in a form, one text box and one Human, Mixed or AI choice per text, or uploads a pack file.
- A pack is kept for 24 hours. A player has at most 5 packs at a time.
- Only the author can see, host, download or delete a pack. To change a pack, the author downloads it, edits the file and uploads it again.

A pack file is a `.json` file:

```json
{
  "name": "Sprint retros, fall 2026",
  "pace": "normal",
  "texts": [
    {"text": "Our burndown chart lies on Mondays...", "answer": "human"},
    {"text": "In conclusion, effective teamwork is...", "answer": "ai"},
    {"text": "We tried pair review this sprint...", "answer": "mixed"}
  ]
}
```

Limits: a name of 1 to 40 characters, 1 to 60 texts, 1 to 5,000 characters per text with at least one that is not a space, and 2 MB per file. The pace and the answers may be in any case, such as `AI`. A file with any other field, or in the old format with `is_ai`, is refused. A refused pack names its first problem and where it is, such as "Text 3: answer must be Human, Mixed or AI." A downloaded pack always uploads again unchanged, and Peer Review links to an example file, `static/example-pack.json`.

The pace sets how long each text stays up: a base time plus one second for every few characters, never more than 5 minutes.

| Pace | Base | Plus 1 second for every |
| --- | --- | --- |
| Quick | 5 seconds | 30 characters |
| Normal | 10 seconds | 20 characters |
| Slow | 15 seconds | 12 characters |

## Look and feel

An office desk with a computer monitor on it. The monitor shows a plain steel-blue desktop in the style of the Windows XP Classic theme: grey windows with navy title bars, message boxes, bevelled buttons, a taskbar and icon-style portraits. The policy lives on the computer, and the judgment happens on paper: the player picks a paper from the inbox on the monitor, the printer prints it, and the player stamps the printout by hand.

| Screen | What is on it |
| --- | --- |
| Title | The sign-in window, with the game's name and a button to make an account |
| Home | Three big buttons: Continue to the campus map (Campus map when there is no story yet), New story, and Peer Review |
| Character creator | Your name, an avatar and a title chosen from fixed lists. Cosmetic only. |
| Campus map | The desktop on the monitor, with an icon for each place. It is the menu, and each place opens its screen in a window. Dean's office, Your office and Registrar: your story, at whatever screen it is on, or Home when there is no story. Faculty lounge: Peer Review. Library: your profile and stats. |
| Memo | An email from the Dean in a window, with a typewriter effect |
| Desk | On the monitor: the inbox, the rulebook, the filing cabinet, and a taskbar with the clock, Patience, policy score, and `???` for the hidden truth ledger. On the desk: a second clock, shown only when the monitor is hidden, the printer, the printout of the chosen paper, and the GRADED and REFERRED stamps |
| Report card | The counts and meters in a row, a table of each paper: your stamp, the policy, the truth and any grievance, and the Next day or Ending button |
| Ending | The ending's name and text, and the epilogue lines described under [Endings](#endings) |
| Peer Review | Opened from Home or from the Faculty lounge on the campus map: the Lounge you are in, if any, the join form, the upload form, a button to write a pack, and your pack list |
| Lounge | The lobby, the text, the clock, the guess stamps, the reveal, the table, the scores and the answers |
| Profile | Your character, your stats, how often you reached each ending, and the Leaderboard and Reset story buttons |
| Leaderboard | The top 20 players by best score |

- Named colors only, listed in How the look is built: the XP Classic greys and navy, a steel-blue desktop, a beige monitor, an office-gray background, cream paper, red, green and blue stamps, and the Lounge's felt table, LED clock and gold places. Every screen uses the same monitor, windows, buttons and taskbar.
- The system's Tahoma-style font for the computer, and a typewriter font for the papers.
- Effects never touch the paper text the player has to judge. The typewriter effect and the printing can be skipped, and are off when the browser asks for reduced motion.
- Sprites are plain images.

### How the look is built

Every screen follows these, so the game looks the same whoever builds it. The stylesheet is `game-web/static/game.css`, and the frame is `game-web/templates/base.html`.

**Colors.** Each color is a variable in `:root`, and the hex values live only there. Use the variable for its role. A new color gets a variable named for what it is, never a hex code or a named color such as `red` in a rule. A test fails on any hex, `rgb()` or `hsl()` color written out after `:root`, and on any `var(--…)` that is not defined. It cannot catch named colors, so a reviewer checks for those. `--inactive-dark` is for a screen not built yet.

| Variable | Used for |
| --- | --- |
| `--office-gray` | The page behind the monitor |
| `--monitor` | The monitor's beige bezel |
| `--desktop` | The screen inside the monitor, the XP Classic steel blue. It stays muted so the windows stand out. |
| `--title-dark`, `--title-light` | The active title bar, a gradient from left to right. `--title-dark` is also the color of links and the game's name. |
| `--inactive-dark`, `--inactive-light` | The title bar of a window that is not in front |
| `--face` | Window and button surfaces |
| `--white`, `--bevel-shadow`, `--bevel-dark` | The edges of the 3D bevel. `--white` is also the title bar text. |
| `--ink` | Text |
| `--ink-faded` | Secondary text on a printout, such as a date |
| `--paper`, `--paper-shade` | The printout and its shading |
| `--tooltip` | Tooltips and hint boxes |
| `--desk`, `--desk-edge`, `--desk-light` | The wooden desk below the monitor |
| `--mat`, `--mat-edge` | The green mat where papers are stamped |
| `--bezel-shade` | The shaded side of the monitor and the printer |
| `--display`, `--light-on` | The printer's display, and the lights of the monitor and the printer |
| `--stamp-red` | REFERRED and DENY, and the error icon |
| `--stamp-green` | GRADED and APPROVE |
| `--monitor-light`, `--monitor-dark`, `--screen-edge`, `--power` | The monitor's bezel, the dark edge of the screen and the power light |
| `--desktop-light`, `--desktop-dark` | The two faint tones of the weave over the desktop |
| `--stamp-blue` | The Mixed stamp |
| `--felt`, `--felt-light`, `--felt-dark`, `--felt-ink` | The card table and the words on it |
| `--led-red`, `--led-red-off`, `--led-green`, `--led-green-off`, `--led-glow-red`, `--led-glow-green` | The clock and the Lounge code. The `-off` colors are the unlit segments. |
| `--gold`, `--gold-light`, `--gold-dark`, `--bronze`, `--bronze-dark` | Scores, and the first, second and third places |
| `--row-stripe` | Every other row of a list or table |
| `--shadow`, `--shade`, `--glint`, `--card-weave`, `--grain-dark`, `--grain-light`, `--ink-grain` | See-through colors for shadows, shine and texture |

**Fonts.** `--font-computer` (Tahoma or the nearest system font) for everything on the monitor, at 11px, with 13px bold headings. `--font-paper` (Courier Prime) only for printouts and paper text. `--font-led` (VT323, served from `static/fonts/vt323/` under its OFL license) only for the clock and the Lounge code. Form controls inherit the font.

**Textures.** `--dither`, `--checker`, `--bezel-grain`, `--paper-grain`, `--felt-grain`, `--weave` and `--scanlines` are gradients kept as variables, so a surface gets its texture by name. Each is drawn with CSS, never an image.

**Building blocks.** Every page is the same monitor: a `.screen` with a `.desktop` of windows above a `.taskbar`. A page's `{% block content %}` already sits inside one window in the middle of the desktop, and `{% block window_title %}` names it. `{% block place %}` names where the player is, on the left of the taskbar after the Home button, and `{% block tray %}` fills its right side, which by default shows who is signed in and a Sign out button. A page with several windows fills `{% block desktop %}` with a `<main class="desktop" data-layout="...">`. The macros in `templates/parts.html` draw the repeated parts: `window()`, `message()`, `guest_card()` and the host's buttons.

| Class or element | What it is |
| --- | --- |
| `.monitor[data-size]` | The beige monitor around the screen. `full` is one 4:3 monitor, as big as the browser allows, for every page but the shift. On a phone it drops its bezel and fills the screen. `desk` stands on the desk, for the shift. |
| `.taskbar` with `.start-button` and `.tray` | The bar at the bottom of the screen: a Home button and the place on the left, and a sunken tray on the right. Every signed-in page has the Home button but home itself and the shift, which empty `{% block start %}`. The shift has none, because leaving it does not stop its clock. |
| `{% block desk %}` | What is below the monitor. Only the shift uses it, for the desk. |
| `.window` | A grey window, with `.title-bar` and then `.window-body` inside |
| `.message-box` | A raised panel with a round red × icon, used for errors. The error box `#error-box` is one. `game.js` shows it when a response fails or the server cannot be reached, and clears it after the next successful request. |
| `button` | Grey and raised, sunken while pressed, with a dotted outline on keyboard focus |
| `input[type="text"]`, `input[type="password"]` | A white, sunken text field with square corners and a dotted outline on keyboard focus. Forms have `novalidate`, so every error is ours, in a `.message-box`, never the browser's own bubble. |
| `.desktop[data-layout]` | A grid of windows. `data-layout` picks where each `[data-window]` goes. `single` is one window in the middle, `shift` places the inbox and the icons by hand, and `map` holds only the campus map's icons. Windows fill the screen during a round and grow with their content otherwise. |
| `.desktop-icons` with `.desktop-icon` | Icons with a name under them, straight on the desktop, such as the campus map's places: down the left, then across, and in rows on a phone |
| `.choices` | An etched `fieldset` of radio buttons with a `legend`, such as the character creator's name, avatar and title |
| `.character` | The profile's avatar, then the character's name and title |
| `.form` with `.note` | Labels above fields, and a short grey note under a field |
| `.menu` with `.menu-item` | The home page's big buttons, each with an icon and two lines |
| `.list-box` with `.status-bar` | A white, sunken list, such as the packs, the final scores or the recap, with an optional sunken line of facts under it |
| `.stats` | A sunken row of numbers, such as the report card's counts |
| `.report-table` | A table in a `.list-box`, with raised column headings |
| `.row[data-align]` | Buttons in a row. `end` puts them on the right, as a dialog's OK. |
| `.title-close` | The × at the right of a title bar. It goes back, or in a Lounge it asks to leave or close. |
| `ask.html` | A window with one question, one action and Back, such as Join, Leave or Close |
| `button:disabled` | A button that waits for something, such as Start before a guest is in: grey, embossed words |
| `.led[data-color]` | A green or red LED readout |
| `.countdown` | The Lounge's LED clock and a `<progress>` bar. `game.js` counts it down, as it does the shift's `.clock`. |
| `.printout` | Tractor-feed paper with holes down both sides, for the paper on the desk and a Lounge text |
| `.stamp`, `.verdict` | Rubber stamps, faint until pointed at and inked when pressed: GRADED and REFERRED on the desk, the three guess stamps in a Lounge, and the big stamp at the reveal. `data-decision` (`graded`, `referred`) or `data-answer` (`human`, `mixed`, `ai`) picks the ink: green, red or blue. |
| `.felt` with `.lounge-card[data-state]` | The card table. A card is face up, face down, waiting, right, wrong or placed. |

**Rules.**
- Bevels come from `box-shadow: var(--raised)` or `var(--sunken)`, never from borders or images. Windows, panels and buttons have square corners. Only the monitor, the objects on the desk and round icons, such as the error icon, are rounded.
- Draw with CSS only: colors, gradients and box shadows. The printer, the mat, the stamps and the pile are drawn the same way. No images or `data:` URIs for window chrome, because the CSP allows only our own files. Sprites and icons are image files in `static/`.
- A variation is a data attribute, as in [code-style.md](code-style.md). For example, the first screen with a window that is not in front adds `.window[data-state="inactive"]`, whose title bar uses the inactive colors. It does not exist yet.
- The look is in the style of the XP Classic theme, never a copy of it. No Microsoft wallpaper, logos, icons, sounds or font files.
- One size of monitor on every laptop and desktop, so every screen is framed the same. A phone is its own screen. Windows stack in one column below 700px wide, and buttons grow to touch size on a touch screen. On a phone the guess stamps and the clock stay on screen while the text scrolls, and the shift's monitor fills the width above a one-column desk.
- The words stay plain and flat: short, everyday words, as few as needed. An error names the problem and stops, such as "Mail room unavailable." or "Page not found.", with no "try again". A button says what it does in one or two words. Window titles and headings are clipped the same way: "Answer", "Guess", "Memo", "Guests 3/10".
- Screenshots are in [look/](look/).

**Adding a screen.** Most screens still to build are one window with a form, a list or a few numbers, so they need no new CSS.

1. Write a template that extends `base.html`. Set `window_title` to one clipped word and `place` to where the player is. Put the page in `content`.
2. Build it from the blocks above: `.form` for fields, `.menu` for big choices, `.list-box` and `.status-bar` for a list, `.stats` for numbers, `.report-table` for a table, `.row[data-align="end"]` for the buttons. A page with several windows fills `desktop` and adds a `data-layout` to `game.css`.
3. Reach for a new class only when no block fits. Then add it to the table above, with a variable for any new color.
4. Let errors go through `abort()` with one flat sentence. The error page and `#error-box` show it.
5. Add a test that renders the page and checks its words, and add its screenshot to [look/](look/).
