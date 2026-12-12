# Homework, Please: architecture

How the game in [game-design.md](game-design.md) is built. How it is deployed is in [deployment.md](deployment.md). How it is tested is in [testing.md](testing.md).

## 1. The system

Four containers on one Digital Ocean Droplet.

```mermaid
flowchart LR
  B[Browser] -->|HTTPS| C[Caddy]
  C --> G[game-web]
  G -->|HTTP, internal| S[submission-service]
  G --> M[(MongoDB)]
  B -->|sign in| GH[GitHub]
  G -->|sign in| GH
```

| Container | What it is | Public | Job |
| --- | --- | --- | --- |
| Caddy | Official `caddy` image | Ports 80 and 443 | HTTPS, and forwards to game-web |
| game-web | Flask, gunicorn | Only through Caddy | Pages, sign-in, story runs, scoring, shop, endings, stats, leaderboard, Lounges |
| submission-service | Flask, gunicorn | No | Builds the rulebook and the papers for a day |
| MongoDB | Official `mongo` image | No | Stores players, story runs and Lounges |

- Only Caddy is reachable from the internet.
- submission-service has no database. It reads its content from files at startup and keeps it in memory (a few KB).
- Only game-web talks to MongoDB, as an app user with rights on the game database only.
- The browser never receives an answer key. Answer keys stay on the server.
- game-web applies werkzeug's `ProxyFix(x_proto=1, x_host=1)`, so Flask knows the request came over HTTPS and sign-in builds an `https://` callback.

## 2. Sign-in

Sign-in is GitHub OAuth through Authlib. We store no passwords and request no email.

1. `GET /login` redirects to GitHub.
2. GitHub redirects to `GET /auth/callback`. Authlib exchanges the code and checks the state value.
3. game-web reads the GitHub user (`id`, `login`) and creates or updates the player, keyed by `github_id`. The players collection has a unique index on `github_id`.
4. game-web stores the `github_id` in Flask's signed session cookie.
5. `POST /logout` clears the session.

The session cookie is `Secure`, `HttpOnly` and `SameSite=Lax`, and lasts 7 days (`session.permanent` is set at sign-in). Authlib is pinned at 1.6.6 or later. Every change that the player chooses to make is a `POST`, so other sites cannot trigger it. The one change a `GET` can cause is the shift timer running out (see Stages), which is the same result whoever asks.

A small `login_required` decorator reads the session. Every page and endpoint needs sign-in, except `/login`, `/auth/callback`, `/health` and static files. Every database query uses the `github_id` from the session, never an id from the URL.

Production has its own GitHub OAuth app with the callback `https://<DOMAIN>/auth/callback`. Each person who runs the game locally has their own app with `http://localhost:8000/auth/callback`. Cookie settings differ in a dev config, because `SESSION_COOKIE_SECURE` breaks sign-in over plain `http://localhost` in some browsers.

## 3. Data

### A player

```yaml
player:
  github_id: 12345678
  github_login: mei-chen
  character:
    name: Professor Chen
    avatar: glasses
    title: Adjunct
  stats:
    stories_finished: 2
    best_score: 240
    endings_reached:            # an ending appears here once it has been reached
      fired: 1
      tenured: 1
    students_saved: 5
    students_wrongly_referred: 3
    lounge_guesses:
      correct: 14
      total: 20
  story_run: null               # filled in while a story is being played
```

| Event | What changes |
| --- | --- |
| Start a story | `story_run` is created. An unfinished run is replaced and adds nothing to the stats. |
| Finish a story | One `update_one`, filtered on the run's stage being `ended`: `stories_finished` +1, `endings_reached.<ending>` +1, `best_score` set to the higher of old and `points_earned`, `students_saved` plus the run's `saved_*` flags, `students_wrongly_referred` plus the run's count, and `story_run` becomes null. Filtering on the stage means a double click counts once. |
| Reset story | `story_run` becomes null. Stats stay as they are. |
| A Lounge finishes | `lounge_guesses.correct` and `lounge_guesses.total` go up. A host does not guess, so a host cannot pad them. |

### A story run

One player has at most one story run. It lives inside the player document, so one read loads everything.

```yaml
story_run:
  seed: 8841203957                # random per run, server only
  stage: shift                    # memo, shift, report, shop or ended
  day: 3
  policy_score: 70                # what you can spend
  points_earned: 110              # what you have earned; never goes down
  patience: 2
  truth_ledger: -1
  students_wrongly_referred: 1
  baskets_bought: 0
  flags: [saved_dana, mei_graded] # things the player's choices have set
  upgrades: [highlighter]
  shift_ends_at: 2026-12-11T15:04:00Z
  papers_today:
    - id: p7f3a9                  # opaque, never says what the paper is
      shown_to_player:            # the only part the browser may see
        student: Mei Chen
        student_id: S-41402
        course: DBS 210
        submitted: 2026-12-09 16:12
        word_count: 588
        detector_score: 91
        excerpt: "..."
        references: []
      answer_key:                 # never sent to the browser
        policy_says: {decision: referred, reason: detector}
        deserves_referral: false
        really_ai_written: false
        if_graded_set_flags: [saved_mei, mei_graded]
        if_referred_set_flags: [mei_referred]
      your_stamp: null            # becomes {decision: graded} or {decision: referred, reason: detector}
  filing_cabinet:                 # papers already stamped, kept for comparing
    - {id: p31bc2, day: 1, student: Mei Chen, excerpt: "..."}
  ending: null
```

### Stages

```mermaid
stateDiagram-v2
  [*] --> memo
  memo --> shift: advance (fetch the day's papers)
  shift --> report: all papers stamped, time is up, or Patience is 0
  report --> shop: advance
  shop --> memo: advance (next day)
  report --> ended: Day 5, Patience is 0, or the Dean is referred
```

When a request arrives after `shift_ends_at`, game-web first stamps each unstamped paper GRADED as an automatic stamp, then moves to `report`. An automatic stamp earns no points and sets no flags. If it goes against the policy it costs Patience, and the truth ledger changes as for any graded paper. There is no background timer. The browser clock is only decoration. Day 0 has no `shift_ends_at`.

Every change to a run is one conditional `update_one`. The filter holds the expected stage and, for a stamp, `your_stamp: null` on that paper. A double click or a second tab matches nothing the second time, so it cannot score a stamp twice, buy twice on one balance, or finish a story twice.

### The mailbox

Papers are shuffled with the run's seed. Paper ids are random and say nothing about the paper. The seed never leaves the server.

### Scoring

Three pure functions in `scoring.py`, one for each meter, following the rules in [game-design.md](game-design.md#scoring). They read the stamp and the paper's answer key. APPROVE is stored as `graded` and DENY as `referred`.

### Flags

When the player stamps a paper, its `if_graded_set_flags` or `if_referred_set_flags` are added to the run's `flags`. Every paper that has a consequence sets a flag on both stamps, for example `mei_graded` and `mei_referred`. A later paper lists `appears_only_if_flags`, and shows only when all of them are present. At the start of each day, game-web sends the run's flags to submission-service, which returns only the matching papers. A story paper whose condition fails is replaced by a generated plain paper, so the day keeps its size.

Flags named `saved_<name>` count as saved students. The flag `referred_dean` ends the run as Whistleblower.

### Endings

`endings.py` holds one function that checks the four endings in order, using `referred_dean`, `patience`, `truth_ledger` and the `saved_*` flags.

### A Lounge

```yaml
lounge:
  code: QXZP
  host_github_id: 12345678
  phase: guessing               # lobby, guessing, revealed or finished
  text_number: 3                # which text is on screen, starting at 1
  texts:
    - {text: "...", is_ai: false}
  players:                      # guests only, at most 30
    - github_id: 87654321
      github_login: kai-lee
      score: 2
      guess_this_round: ai      # human, ai or none
  delete_after: 2026-12-12T15:00:00Z
```

A database TTL index deletes the Lounge after `delete_after`. Only the player whose id is `host_github_id` may start or advance it. A phase change is a conditional update filtered on the expected phase and text number, so a double "Next" cannot skip a reveal.

### Live updates

There are no sockets. Each Lounge screen asks the server for its own view every 2 seconds with `hx-trigger="every 2s"`. When the Lounge is finished, the server answers with status 286 and htmx stops asking. The view is rendered per player, and a text's answer is in the HTML only when the phase is `revealed`.

## 4. submission-service

Stateless. Reads the files in `content/` at startup and checks them with pydantic. If a file is invalid, the service refuses to start.

| Endpoint | Returns |
| --- | --- |
| `GET /api/rulebook/<day>` | The rules in force that day, as text for the player |
| `POST /api/batches` with `{day, flags, seed}` | The day's memo and papers, with answer keys |
| `GET /health` | `{"status": "ok"}` |

### Content files

```
submission-service/content/
  week.yaml          each day: memo, rules in force, which papers to build
  courses.yaml       each course: code, title, deadline, word limit, library
  roster.yaml        each student: name and id
  phrases.yaml       the five listed AI phrases
  fragments.yaml     sentences used to build generated papers
  stories/
    dana.yaml
    mei.yaml
    gus.yaml
    kai-and-lena.yaml
    dean.yaml
```

### week.yaml

```yaml
days:
  - day: 3
    memo: |
      AI policy v1.1. Every paper now shows an AI likelihood.
      Refer at 80% or above. 98% accurate.*
    rules_in_force:
      - staff_exempt
      - my_courses
      - on_time
      - on_roster
      - word_limit
      - ai_phrase
      - detector
    generated_papers:               # the story papers for the day fill the rest of the mailbox
      - kind: policy_gets_wrong
      - kind: policy_gets_right
```

The days' totals are 3, 5, 6, 7, 8 and 8 papers. A test checks that story papers plus generated papers equal the day's total for every flag combination.

### Rules

`rules.py` holds one small function per rule name. The names in `rules_in_force` must match.

`policy_says` is computed, not written by hand. The rules in force run in this order. The first one a paper breaks gives the referral reason. If none is broken, the answer is graded. `staff_exempt` is the exception: it answers graded at once for a staff paper.

| Rule name | From day | Referral reason |
| --- | --- | --- |
| `staff_exempt` | 0 | (answers graded) |
| `my_courses` | 0 | Not my course |
| `on_time` | 0 | Late |
| `on_roster` | 1 | Not on roster |
| `word_limit` | 1 | Over limit |
| `ai_phrase` | 2 | AI phrase |
| `detector` | 3 | Detector at 80% or more |
| `real_citations` | 4 | Fake citation |

Suspected AI is not a rule. It is always available to the player and never matches the policy's reason.

Forms use one more rule, `form_rule`: approve withdrawals and loss notices, deny an appeal at 80% or more.

### Generating papers

`generate_batch(day, seed, flags)` returns the day's papers. It is a pure function: the same arguments always give the same batch, so nothing is stored.

1. Take the story papers for the day whose `appears_only_if_flags` are all in `flags`.
2. Take the `generated_papers` list for the day from `week.yaml`, and add plain papers for any story paper that was skipped.
3. Build each generated paper from the fragments, rendered with Jinja. The text, course, student, submit time and references come from one seeded random generator.
4. Set `really_ai_written`, then `detector_score`, then work out `policy_says` with the rules, then set `deserves_referral`.
5. Shuffle with the seed and give each paper a random-looking id.

### The detector

`detector_score` is a number from 0 to 100. It comes from whether the paper is AI written, which generation of AI wrote it, and a hidden formality value from 0 to 1.

| Paper | Score |
| --- | --- |
| Human | `5 + 80 * formality`, plus small seeded noise |
| AI generation 1 (Days 2 and 3) | About 85, plus noise. Uses the listed phrases. |
| AI generation 2 (Days 4 and 5) | Between 3 and 30, plus noise. Uses only soft tells. |

The ranges overlap, so no score alone gives the answer. Formal humans score high and new AI scores low, which is how the policy decays. Story papers have a hand-set `detector_score` instead. The daily numbers are in [game-design.md](game-design.md#how-the-policy-decays), and a test checks them against the real story and generated papers.

### A story file

One file per story. Each paper is written like this:

```yaml
story: Mei
student: Mei Chen
papers:
  - id: mei-day-3
    day: 3
    role: collision                 # meet, pressure, collision, consequence or epilogue
    appears_only_if_flags: []
    paper:                          # what the player sees
      student: Mei Chen
      student_id: S-41402
      course: DBS 210
      submitted: 2026-12-09 16:12
      word_count: 588
      detector_score: 91
      references: []
      text: |
        Normalization reduces redundancy; however, it can increase
        the cost of joins.
    answer_key:                     # what the player must never see
      really_ai_written: false
      deserves_referral: false
      policy_says: {decision: referred, reason: detector}   # a test checks the rules agree
      clue: Her Day 1 paper has the same style and was written before any AI policy.
      if_graded_set_flags: [saved_mei, mei_graded]
      if_referred_set_flags: [mei_referred]
  - id: mei-day-4
    day: 4
    role: consequence
    appears_only_if_flags: [mei_referred]    # her appeal
    form: appeal
    # paper and answer_key as above
```

To add a story, add one YAML file. No Python changes.

## 5. Front end

- Server-rendered Jinja pages. htmx swaps fragments. game-web returns HTML. submission-service returns JSON.
- htmx is configured with a `<meta name="htmx-config">` tag so it adds no inline styles and evaluates no code. Templates have no inline `style` or event attributes.
- A small handler shows an error on screen when a response is 4xx or 5xx.
- One small `game.js` for the shift clock and the typewriter effect.
- Vendored under `game-web/static/`, pinned, no CDN: htmx and two pixel fonts.
- A hand-written stylesheet with the color palette as CSS variables.
- Jinja escapes all text, including uploaded texts.

## 6. Dependencies

| Group | Packages | What each is for |
| --- | --- | --- |
| game-web | Flask | The web framework |
| | gunicorn | Production server |
| | pymongo | MongoDB access |
| | Authlib | GitHub sign-in |
| | requests | Calls to submission-service |
| | pydantic | Checks uploaded files |
| submission-service | Flask, gunicorn | Web framework and production server |
| | pydantic | Checks the content files |
| | PyYAML | Reads the content files |
| Tests | pytest, pytest-cov, mongomock, responses | See [testing.md](testing.md) |
| Tooling | black, pylint | Formatting and linting, as the course requires |
| Front end | htmx, two pixel fonts | Fewer lines of JavaScript, and the look |

## 7. Repo layout

```
game-web/
  app/
    __init__.py            create the app
    login.py               GitHub sign-in, login_required
    players.py             profile, character, stats, reset story
    story_run.py           the routes for a story run
    scoring.py             the three scoring functions
    endings.py             pick the ending
    shop.py                items and buying
    leaderboard.py
    mailroom_client.py     calls submission-service
    lounges.py             Lounge routes
  templates/
  static/
  tests/
  Dockerfile
  requirements.txt
  pytest.ini
submission-service/
  app/
    __init__.py
    routes.py
    schemas.py             pydantic models
    rules.py               one function per rule name
    generator.py
    detector.py
    content_loader.py      reads and checks content/
  content/                 see section 4
  tests/
  Dockerfile
  requirements.txt
  pytest.ini
Caddyfile
docker-compose.yml
docker-compose.prod.yml
deploy.sh
.env.example
.github/workflows/game-web.yml
.github/workflows/submission-service.yml
CLAUDE.md, AGENTS.md, .github/copilot-instructions.md   agent instructions, added in a later step
docs/
ai/decisions.md
ai/report.md
```

The instructor's files are never edited or removed: `.automations/`, `.claude/settings.json`, `.cursor/hooks.json`, `.codex/hooks.json`, `.github/hooks/`, `.github/workflows/event-logger.yml`.

## 8. Who builds what, and in what order

| Person | Owns |
| --- | --- |
| A | submission-service: rules, generator, detector, content loader, routes |
| B | game-web story: sign-in, players and stats, story run, scoring, endings, shop, leaderboard |
| C | Templates, stylesheet, sprites, and writing the story files, memos, near-misses and epilogues |
| D | Dockerfiles, compose files, Caddy, both workflows, the Droplet, README |
| E | Lounges and uploads |

1. Agree the response shape of `POST /api/batches`. Everyone codes against it.
2. A and B work against that shape in parallel. B uses a fake submission-service in tests.
3. D gets a "hello" version of both services deployed early, so the pipeline is proven before features arrive.
4. C writes story files against the format in section 4.
5. E works in parallel once sign-in exists.

If time runs short, cut in this order: the leaderboard, the campus map and character creator (a plain menu instead), then Lounges.

## Course notes

[Flask and pymongo](https://knowledge.kitchen/content/courses/software-engineering/notes/flask-pymongo/).
