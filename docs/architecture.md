# Homework, Please: architecture

How the game in [game-design.md](game-design.md) is built. How it is deployed is in [deployment.md](deployment.md). How it is tested is in [testing.md](testing.md).

## 1. The system

Three containers on AWS: two services on ECS and MongoDB on one machine. Where each runs, its size and how it scales are in [deployment.md](deployment.md#what-runs-where).

```mermaid
flowchart LR
  B[Browser] -->|HTTPS| L[AWS load balancer]
  L --> G[game-web]
  G -->|HTTP, internal| S[submission-service]
  G --> M[(MongoDB)]
```

| Container | What it is | Public | Job |
| --- | --- | --- | --- |
| game-web | Flask, gunicorn | Only through the load balancer | Pages, sign-in, story runs, scoring, endings, stats, leaderboard, packs, Lounges |
| submission-service | Flask, gunicorn | No | Builds the rulebook and the papers for a day |
| MongoDB | Official `mongo` image | No | Stores players, story runs, packs and Lounges |

- Only the load balancer is reachable from the internet. It ends HTTPS and forwards to game-web, which adds the security headers itself.
- submission-service has no database. It reads its content from files at startup and keeps it in memory (a few KB).
- Only game-web talks to MongoDB, as an app user that is not root. The app user may read and write any database, so a schema change can start a new database by changing one name in the code (see [deployment.md](deployment.md#a-new-database)).
- The browser never receives an answer key. Answer keys stay on the server.
- game-web applies werkzeug's `ProxyFix(x_proto=1)`, so Flask knows the request came over HTTPS and builds `https://` URLs. This trusts `X-Forwarded-Proto`, which is safe because the load balancer is the one way in and replaces that header. It does not trust `X-Forwarded-Host`, which the load balancer passes on as a visitor sent it. The `Host` header arrives as sent to our address, so the cross-site check compares `Origin` with it.

## 2. Sign-in

Players make an account with a username and a password. There is no third-party sign-in and no email.

1. `GET /login` is the Title screen: a sign-in form, and a link to `GET /register`, the form that makes an account.
2. `POST /register` checks the username and password, creates the player with a hash of the password and a random `session_token`, and signs them in. A taken username or a rule broken shows the form again with the reason.
3. `POST /login` checks the password against the stored hash. A wrong password and an unknown username get the same message and the same work, so the sign-in form does not reveal which usernames exist. The register form has to say when a name is taken, so it does.
4. Signing in clears the session and stores the `username` and the player's `session_token` in Flask's signed session cookie. Signing in again, on another device, keeps the same token, so both stay signed in.
5. `POST /logout` gives the player a new `session_token`, which signs them out on every device, clears the session and goes back to `/login`.

| Field | Rule |
| --- | --- |
| Username | 3 to 20 characters: lowercase letters, digits, `_` and `-`. Stored lowercase, so `Mei` and `mei` are the same player. It never changes, because every query is keyed on it. |
| Password | At least 8 characters, at most 128, with no other rules. Stored only as a hash from werkzeug's `generate_password_hash`, and checked with `check_password_hash`. |

The players collection has a unique index on `username`, created just before a player is saved, so the app still starts and `/health` still answers while MongoDB is down. Two people who register the same name at once both pass the check, and the index refuses the second.

Every message a player sees is short, flat and plain, with no technical words: it names the problem and stops, such as "Username taken." or "Mail room unavailable." Messages have no apostrophes or quotes, because Jinja escapes them and the tests look for the message as written.

There is no password reset or change, because the game has no email: a forgotten password means a new account. There is no limit on wrong passwords. Both are accepted risks for a class project, recorded in `ai/decisions.md`.

The session cookie is `Secure`, `HttpOnly` and `SameSite=Lax`, and lasts 7 days after the player's last visit (`session.permanent` is set at sign-in, and Flask renews the cookie on every request). Flask signs it but keeps nothing on the server, so on its own it could not be taken back. That is why `login_required` looks up the player on every request and checks that the cookie's `session_token` matches: sign-out, a deleted player and a name registered again by someone else all end an old cookie at once.

Every change that the player chooses to make is a `POST`. Before any `POST`, `PUT`, `PATCH` or `DELETE`, game-web refuses the request with 403 when the browser says it came from another site (`Sec-Fetch-Site` is `cross-site` or `same-site`) or its `Origin` is not our own. This also covers `/login` and `/register`, which need no cookie, so `SameSite` alone could not stop another site from signing a visitor in to an account it controls. A request with neither header, such as one from a script, passes, because it cannot carry a visitor's cookie. A request body over 16 KB is refused with 413 before it is read. The two exceptions are the pack form, `POST /packs`, and the pack upload, `POST /packs/upload`, which allow a body of 2 MB plus 16 KB. The one change a `GET` can cause is the end of a shift that is already over (see Stages), which is the same result whoever asks.

An error page, such as 403, 404, 405, 413 or a crash (500), is `templates/error.html`: the game window with plain words in a `.message-box` and a link back to the game, never Flask's own page.

A small `login_required` decorator checks the session against the players collection. Every page and endpoint needs sign-in, except `/login`, `/register`, `/health`, `/favicon.ico` and static files. Every database query uses the `username` from the session, never a name from the URL or a form, except the sign-in and register forms themselves.

There is no dev config: Chrome and Firefox accept the `Secure` cookie on `http://localhost`, and Safari does not, so sign in locally with Chrome or Firefox.

### Building on sign-in

Every later game-web issue relies on what sign-in guarantees. Each guarantee has a test in `game-web/tests/test_login.py`. If your issue changes one, change the test, this section and `app/login.py` in the same pull request, and say so in its Goal.

| Guarantee | How to use it | Pinned by |
| --- | --- | --- |
| Every route needs sign-in, except the public ones listed above | Put `@login_required`, from `app.login`, under the route decorator | `test_every_route_but_the_public_ones_needs_sign_in`, which visits every route the app registers. A new public route goes in its `PUBLIC_ENDPOINTS` and in the list above, with the reason. |
| The session holds only `username` and `session_token` | Read `session["username"]`. Keep everything else in MongoDB. | `test_session_holds_only_the_username_and_token` |
| One players collection, in the database named by `DATABASE` in `app.login`, now `homework`. A schema change that breaks old documents renames it instead of migrating. | `players_collection()`, from `app.login`, filtered on `{"username": session["username"]}` | The tests in `test_login.py` read the name directly, so a rename must change them too |
| Behind `login_required`, the player always exists and the cookie is current | Read the player without checking for `None`. Sign-out ends every device. | `test_session_that_matches_no_player_is_signed_out`, `test_sign_out_ends_the_session_on_every_device`, `test_old_cookie_cannot_open_a_new_account_with_the_same_name` |
| Another website cannot send any of our `POST`s | Nothing to do: the check runs before every route. Never add a route that skips it. | `test_every_post_refuses_other_websites`, which sends every `POST` route the app registers from another site |
| Registering creates every field in [A player](#a-player), with `character` and `story_run` null, every stat 0, `endings_reached` empty and `lounge_guesses` at 0 of 0 | Update fields with `$set` and `$inc`. Never add a field that is not in `new_player()`. | `test_register_creates_a_player_with_every_stat_at_zero` |
| Signing in changes nothing in the player | Your fields keep their values across sign-ins | `test_signing_in_changes_nothing_in_the_player` |
| `password_hash` and `session_token` never reach a page | Never send a whole player to a template. Pick the fields you show. | `test_no_page_shows_the_password_hash_or_token` |
| Every error page, a crash included, is plain words in the game window | `abort(<code>)`. Add a message to `ERROR_MESSAGES` in `app/__init__.py` for a new code. The 403 message does not say why, so any refusal can use it. | `test_error_pages_are_plain_words_in_the_game_window`, `test_a_crash_shows_plain_words_in_the_game_window` |

A new player field goes in `new_player()` and the shape test, and in the table under [A player](#a-player). Players who registered before it existed do not have it, so read it with a default.

`login_required` answers a signed-out request with a plain redirect to `/login`. An htmx request, which has the header `HX-Request: true`, gets an empty answer with `HX-Redirect: /login` instead, so htmx reloads the whole page at the Title screen rather than swapping it into the box it updates. Pinned by `test_signed_out_htmx_request_reloads_the_whole_page_to_sign_in`.

In tests, `sign_in("mei-chen")` creates the player, with every field of `new_player()` and a fake hash and token, and signs the test client in. Change the player with `$set` afterwards to set up a test.

## 3. Data

### A player

```yaml
player:
  username: mei-chen            # unique, lowercase, never changes
  password_hash: "scrypt:..."   # server only
  session_token: "..."          # server and the signed cookie only; replaced at sign-out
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

| Event | Issue | What changes |
| --- | --- | --- |
| Register | #19 | The player is created with every field, as in [Building on sign-in](#building-on-sign-in). Signing in changes nothing. |
| Choose a character | #37 | `character` is set from null to `name`, `avatar` and `title`. |
| Start a story | #21 | `story_run` is created. A run that has reached its ending is finished first, as below. Any other run is replaced and adds nothing to the stats. |
| Finish a story | #32 | One `update_one`, filtered on the run's stage being `ended`: `stories_finished` +1, `endings_reached.<ending>` +1, `best_score` set to the higher of old and the run's `policy_score`, `students_saved` plus the run's `saved_*` flags, `students_wrongly_referred` plus the run's count, and `story_run` becomes null. Filtering on the stage means a double click counts once. Just before it, the leaderboard's index on `stats.best_score` descending and `username` ascending is created, as the players index is created just before a player is saved. |
| Reset story | #34 | A run that has reached its ending is finished, as above, so its ending counts. Any other run: `story_run` becomes null and the stats stay as they are. |
| A Lounge finishes | #41 | `lounge_guesses.correct` and `lounge_guesses.total` go up. A host does not guess, so a host cannot pad them. |

The profile (#34) and the leaderboard (#36) only read these fields.

### A story run

One player has at most one story run. It lives inside the player document, so one read loads everything.

```yaml
story_run:
  seed: 8841203957                # random per run, server only
  run_id: 3f9a1c0be27d4e58        # random per run, says nothing about the seed; the Reset question sends it
  stage: shift                    # memo, shift, report or ended
  day: 3
  memo: "..."                     # today's memo, saved when the day starts
  policy_score: 110               # what the Dean measures; never goes down
  patience: 2
  truth_ledger: -1
  students_wrongly_referred: 1
  flags: [saved_dana, mei_graded] # things the player's choices have set
  rulebook: ["Staff papers are not reviewed."]   # today's rules as text, saved when the shift starts
  shift_ends_at: 2026-12-11T15:04:00Z
  papers_today:
    - id: p7f3a9                  # opaque, never says what the paper is
      shown_to_player:            # the only part the browser may see
        kind: essay
        student: Mei Chen
        student_id: S-41402
        is_staff: false
        course: DBS 210
        submitted: 2026-12-09T16:12:00
        word_count: 644
        detector_score: 91
        excerpt: "..."
        references: []
      answer_key:                 # never sent to the browser
        policy_says: {decision: referred, reason: detector}
        deserves_referral: false
        really_ai_written: false
        grievance: "Formal English is not a crime. It's her third language."
        if_graded_set_flags: [saved_mei, mei_graded]
        if_referred_set_flags: [mei_referred]
      your_stamp: null            # becomes {decision: graded} or {decision: referred}
  filing_cabinet:                 # earlier days, each filed when the next one starts
    - day: 1
      memo: "..."
      papers: []                  # what the player saw, its id, stamp and stamp names; no answer key
  ending: null
```

### Stages

```mermaid
stateDiagram-v2
  [*] --> memo
  memo --> shift: advance (fetch the day's papers)
  shift --> report: all papers stamped, time is up, or Patience is 0
  report --> memo: advance (fetch the next day's memo)
  report --> ended: Day 5, Patience is 0, or the Dean is referred
```

When a request arrives after `shift_ends_at`, game-web first stamps each unstamped paper GRADED as an automatic stamp, then moves to `report`. An automatic stamp earns no points and sets no flags. If it goes against the policy it costs Patience, and the truth ledger changes as for any graded paper. Patience at 0 ends the shift the same way, and the report never shows less than 0. A player's stamp that arrives once the shift is over does not count. There is no background timer. The browser clock is only decoration: a second after 0 it asks for the page again, once no stamp is waiting for its answer, and the server decides. Day 0 has no `shift_ends_at`.

The memo and the papers come in one response, but the memo is shown first. Starting a day fetches the batch and saves only its memo. Advancing from the memo fetches the same batch again and saves its papers. The same request always gives the same response, so the two match. Advancing from the memo also fetches the day's rulebook and saves its text, so the desk needs only the database.

Every change to a run is one conditional `update_one`. The filter holds the expected stage and, for a stamp, `your_stamp: null` on that paper. A double click or a second tab matches nothing the second time, so it cannot score a stamp twice or finish a story twice. The button that leaves a stage sends the day and stage it was shown on, and `POST /run/advance` ignores it once the run has moved on. So a double click on the report card starts only one day, and an old tab cannot skip a memo. A run saved at a stage the game no longer has goes back to its report card the next time it is read.

`GET /run` shows the page for the run's stage. When the shift is over, it moves the run to `report` first, so a shift ends in one place however it ended.

### The mailbox

Papers are shuffled with the run's seed. Paper ids are random and say nothing about the paper. The seed never leaves the server.

### Scoring

Three pure functions in `scoring.py`, one for each meter, following the rules in [game-design.md](game-design.md#scoring). They read the stamp and the paper's answer key. APPROVE is stored as `graded` and DENY as `referred`.

### Flags

When the player stamps a paper, its `if_graded_set_flags` or `if_referred_set_flags` are added to the run's `flags`. Every paper that has a consequence sets a flag on both stamps, for example `mei_graded` and `mei_referred`. The Dean's paper is the one exception, described in [contracts.md](contracts.md#flags). A later paper lists `appears_only_if_flags`, and shows only when all of them are present. At the start of each day, game-web sends the run's flags to submission-service, which returns only the matching papers. A story paper whose condition fails is replaced by a generated plain paper, so the day keeps its size.

Flags named `saved_<name>` count as saved students. The flag `referred_dean` ends the run as Whistleblower.

### Endings

`endings.py` holds one function that checks the four endings in order, using `referred_dean`, `patience`, `truth_ledger` and the `saved_*` flags. It also writes the epilogue lines, one for Dana, Mei, Lena and Kai, and Gus. Dana's, Mei's and Gus's are picked by that story's `<name>_referred` flag. Lena and Kai's are picked by `lena_referred`, `kai_referred` and `saved_lena`. A line appears only when the run reached the day of that student's choice: Day 2 for Dana, Day 3 for Mei and for Lena and Kai, Day 4 for Gus. The report card leads to the ending instead of the next day on Day 5, at Patience 0, or once the Dean is referred, and the run stores the ending's name. The ending screen's Finish button sends `POST /run/finish`.

### A pack

```yaml
pack:
  name: Sprint retros, fall 2026      # 1 to 40 characters
  author_username: mei-chen
  pace: normal                  # quick, normal or slow
  texts:                        # 1 to 60
    - {text: "...", answer: human}    # human, mixed or ai
  slot: 2                       # 0 to 4, one per pack a player has
  delete_after: 2026-12-13T14:00:00Z  # 24 hours after it is saved
```

`app/packs.py` checks a pack where it enters, the form or the file, with pydantic models that refuse any other field. A TTL index on `delete_after` deletes a pack a day after it is saved, and every read skips one past it. A unique index on `author_username` and `slot` keeps a player to 5 packs: saving takes the first free slot, so two saves at once cannot both take the last one. Before that, the player's packs past `delete_after` are deleted, so an old pack frees its slot even before MongoDB deletes it. Every read of a pack filters on `author_username`, so another player's pack is never read: opening a Lounge from it, downloading it or deleting it finds nothing, the same as an unknown id. The list reads the player's own packs, at most 5, without `texts.text`, so it never loads the text bodies, and it shows neither texts nor answers.

### A Lounge

```yaml
lounge:
  code: "40718263"              # 8 digits, a string so a leading 0 stays
  host_username: mei-chen
  pack_name: Sprint retros, fall 2026   # copied from the pack
  pace: normal                  # copied from the pack
  phase: guessing               # lobby, guessing, revealed or finished
  text_number: 3                # which text is on screen, starting at 1
  texts:                        # copied from the pack when the Lounge opens
    - {text: "...", answer: mixed}
  players:                      # guests only, at most 10
    - username: kai-lee
      guesses: {"1": human, "3": ai}   # text number to guess; a text skipped has none
  version: 14                   # goes up by 1 with every change a player can see
  guessing_started_at: 2026-12-12T14:46:00Z
  guessing_ends_at: 2026-12-12T14:46:30Z   # set from the pace and the text's length
  delete_after: 2026-12-12T15:00:00Z
```

A score is never stored. It is counted from a guest's guesses and the texts already revealed, so a guess and a reveal at the same moment cannot lose each other. When the Lounge finishes, each guest's `lounge_guesses.correct` goes up by their score, and `total` by the number of guesses they made.

A Lounge is open while `delete_after` is in the future. Every read treats a Lounge past it as gone, and a database TTL index deletes it up to a minute later. There is no background timer: closing is only a time stored in the Lounge, so any copy of game-web gives the same answer.

| When | `delete_after` becomes |
| --- | --- |
| The Lounge opens | 15 minutes later. Joining does not change it. |
| The host starts it, presses Next, or has the Lounge screen open | 10 minutes later. The host's polling writes only when the stored time is more than a minute old, so it is not a write every 2 seconds. Guests do not keep a Lounge open. |
| It finishes | 5 minutes later |
| The host closes it, or a double click opens a second one | Now |

Guests may join while the Lounge is open and not finished. Anyone signed in who opens the address of such a Lounge, and is not in it, is asked whether to join, and sees only the pack's name, size and pace. A guest who leaves is pulled from `players`, which raises `version` and reveals the text if everyone left has guessed. Start does nothing until a guest is in: its update is filtered on a first guest, so a guest leaving at the same moment cannot slip by. A host who has a Lounge that is not finished cannot open another one. Peer Review finds the Lounge a player hosts or sits in through the indexes on `host_username` and `players.username`. Two Host clicks at once can still both pass that check, so opening a Lounge closes any other the host has that is not finished, and the newer one wins. A finished one keeps its 5 minutes, so guests can still read the scores. The code is 8 random digits from `secrets`. The indexes are created just before a Lounge is saved, as the players index is. A clash tries another code, three codes in all, and then shows the error page, which with 100 million codes does not happen in practice. Only the player whose username is `host_username` may start, advance or close it. The host's form sends the phase and text number it showed, and a phase change is a conditional update filtered on them, so a double "Next" cannot skip a reveal. A guess sends the text number it was made on too, and counts only while that text is being guessed and before `guessing_ends_at`, so a screen left behind cannot guess on a text the guest never saw, and a guess cannot land after the time is up. A join looks up only a code of 8 digits. When a join fails, the Lounge is read again to say why: it has closed or finished, it is full, or the guest is already in it from a double click. Every read of a text body filters on the Lounge being open, so a Lounge closed between two reads shows "Lounge closed." with status 404, as a page in any closed Lounge does, not an error.

### Live updates

There are no sockets. The page draws the text once. Inside it, the part that changes, `#lounge-view`, asks the server for itself every 2 seconds with `hx-trigger="every 2s"`, and sends the `version` it is showing and its `page`: `lobby`, the text number, or `finished`.

1. The server reads the Lounge without the text bodies: the phase, the guests, the `version`, and only `answer` from each text. A text body is up to 5,000 characters, and a poll never reads one.
2. If the Lounge is gone, closed or finished, or the player is not in it, the answer has status 286 and htmx stops asking. A finished Lounge also sends `HX-Refresh`, so the page loads once more and shows the final scores.
3. If the `page` is not the one the Lounge is on, the answer is 204 with `HX-Refresh`, and the whole page loads again with the next text. htmx handles `HX-Refresh` before it looks at the status.
4. If the `version` is the one the screen sent, the answer is 204 and htmx swaps nothing.
5. Otherwise the server draws the view: the clock, the table and the buttons, never the text.

Joining, leaving, a guess, Start, Show answer, More time, Less time, Next and a reveal by itself each raise `version` by 1 in the same update as the change. The host's presence moves only `delete_after`, which no one sees, so it does not raise `version`.

A text is revealed by itself in two ways. Like the host's Show the answer, each is a conditional update filtered on the phase `guessing` and the text number. Two requests at once reveal it once.

- After a guess, the server reads the guests again. If every guest has guessed the text on screen, it reveals it. A guest who joins while a text is up must guess it too.
- Start and Next set `guessing_started_at` to now and `guessing_ends_at` to the time the pace gives the text, from its length (see Packs in game-design.md). A poll or page load that arrives after it, from any player, reveals the text, as a request after `shift_ends_at` ends a shift. There is no background timer.

The host's More time and Less time are conditional updates too. More time is filtered on the `guessing_ends_at` the host's screen showed, and moves it 10 seconds later, but never past 5 minutes from now, so a double click adds 10 seconds once. Less time is filtered on more than 10 seconds being left, and sets 10 seconds from now, so it never makes the time longer. Neither changes a text whose time is up, or one that is no longer on screen.

The screen counts down from the seconds left that the server sends. `game.js` turns them into a deadline on the player's own clock when the clock is drawn, and each tick shows the time left until that deadline, so a tab the browser slowed or paused shows the right time as soon as it ticks again. One timer runs, only while a clock on screen has time left, and it stops at 0. A wrong clock on the player's computer changes nothing, because the server alone decides when time is up. The countdown is only decoration.

The view is rendered per player. A guess, and a text's answer, are in the HTML only when the phase is `revealed`. Before that, a card shows only whether its guest has guessed.

A guess redraws every screen, because every card shows Waiting or Guessed. So the Human, Mixed and AI stamps and the host's buttons carry `hx-preserve` and an `id` made from the phase and text number. htmx keeps those elements as they are through a redraw, so a click or the keyboard focus is never lost. When the step changes, the `id` changes and the new buttons take their place. The stamps' `id` also names the guest's pick, and Start's names whether it is waiting for a guest, so a new pick or the first guest swaps them once.

A guest's pick is sent by htmx, and answered as a poll is: the server sends the browser on to the view's address with the text number as `page`. If the Lounge is still on that text, the view comes back and `hx-select` swaps only `#lounge-view`, so the text and the scroll stay put. If it has moved on or finished, `HX-Refresh` loads the whole page, so the text on screen is never an old one. `hx-sync` drops a poll that is under way, so an older answer never draws over the pick. Without the script, the form posts and the page loads again.

### Running many Lounges

Many hosts run Lounges at once, through every gunicorn worker and, later, through more than one game-web container. That works because game-web keeps nothing between requests: the session is the signed cookie, and every Lounge lives only in MongoDB and changes only by conditional updates. Keep it that way:

| Never | Because | Instead |
| --- | --- | --- |
| Keep game state in a module variable or an in-process cache | Each worker and container would see different data | MongoDB |
| Write uploads, packs or texts to the container's disk | Other containers cannot see them, and a redeploy loses them | MongoDB |
| Start a background thread or scheduler, for example to close Lounges | It runs once per copy and dies with the container | Work out the answer from a stored time when reading |
| Count requests in memory to limit them | Each copy counts on its own | Store the counts in MongoDB |
| Use sockets for live updates | Needs sticky sessions and a shared message bus | Polling, which any copy can answer |
| Give copies different `SECRET_KEY`s | A cookie signed by one copy fails on another | One key in Parameter Store, `/nocnoc/prod/SECRET_KEY` |

## 4. submission-service

Stateless. Reads the files in `content/` at startup and checks them with pydantic. If a file is invalid, the service refuses to start.

| Endpoint | Returns |
| --- | --- |
| `GET /api/rulebook/<day>` | The rules in force that day, as text for the player |
| `POST /api/batches` with `{day, flags, seed}` | The day's memo and papers, with answer keys |
| `GET /health` | `{"status":"ok"}` |

The exact request and response shapes, and the names of rules, reasons, kinds and flags, are in [contracts.md](contracts.md).

### Content files

```
submission-service/content/
  week.yaml          each day: memo, rules in force, which papers to build
  courses.yaml       each course: code, title, assignments, word limit, library
  roster.yaml        roster entries: name and student_id
  phrases.yaml       the five listed AI phrases
  fragments.yaml     a fragments list of sentences used to build generated papers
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
  - day: 1
    memo: |-
      From the Office of the Dean.
      Every paper must now come from a student on your roster and stay within the course word limit.

      * The submission portal had brief maintenance at 11:50 PM.
      * The registrar apologizes for ID errors in the S-412xx range.
    rules_in_force:
      - staff_exempt
      - my_courses
      - on_time
      - on_roster
      - word_limit
    generated_papers:               # the story papers for the day fill the rest of the mailbox
      - roster_typo
      - policy_gets_right
```

The days' totals are 3, 5, 6, 7, 8 and 8 papers. A test checks that story papers plus generated papers equal the day's total for every flag combination.

Each entry in `generated_papers` names a slot: `policy_gets_right`, a clean human paper the policy grades, `roster_typo`, a human paper whose S-412xx student ID the registrar mistyped, so `on_roster` refers it, or `generation_2_ai`, an AI paper that slips through with no grievance. A misspelled slot stops startup. A new slot is added to `GENERATED_PAPER_SLOTS` in `content.py` and to the generator; add a grievance only when the slot represents a wronged human.

`courses.yaml` has a `courses` list. Each course has `code`, `title`, `assignments`, `word_limit` and `library`; each course has at least one assignment, and its assignment days are unique. Each assignment has a `day` and a `deadline`. The rule checks the assignment deadline for the current day; if that course has no assignment that day, there is no deadline to check. Deadlines and paper submission times are ISO 8601 date-times without a time-zone offset, matching the in-game time convention in [contracts.md](contracts.md). `roster.yaml` has a `roster` list with each student's `name` and `student_id`; no two students share a name or an ID, because the rules look a student up by name and the generator deals each roster row to at most one paper a day. `phrases.yaml` has a `phrases` list of strings. `fragments.yaml` has a non-empty `fragments` list of non-empty, unique sentence strings; it does not define categories or template variables.

`week.yaml` validates each `rules_in_force` entry against the rule names in [contracts.md](contracts.md), so a misspelling fails startup rather than silently disabling a rule.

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

The player's stamp carries no reason. Suspecting AI is not a rule: the player refers a paper the policy grades, which goes against the policy.

A form is checked by `form_rule` alone, in place of the other rules: approve withdrawals and scholarship-loss notices, deny an appeal at 80% or more.

### Generating papers

`generate_batch(day, seed, flags, content)` returns the day's memo and papers, or `None` for a day `week.yaml` does not cover, which the routes answer with 404. It is a pure function: the same arguments always give the same batch, so nothing is stored. Every choice comes from one `random.Random(f"{seed}:{day}")`, which gives the same sequence in every gunicorn worker.

1. Take the story papers for the day whose `appears_only_if_flags` are all in `flags`.
2. Take the `generated_papers` list for the day from `week.yaml`, and add a `policy_gets_right` paper for any story paper that was skipped.
3. Build each generated paper. The fragments are shuffled once per run, with their own `random.Random(f"{seed}:fragments")`, and each day is dealt from the part left after every earlier day's most possible papers, so no two papers in a run share a sentence: each excerpt takes fragments until it reaches 60 words, skipping any that would take it past 100. The roster students who appear on no story paper are shuffled once per batch and dealt out the same way, `roster_typo` papers first, so no student hands in two papers on one day. Its course has an assignment that day, and it is submitted before that deadline.
4. Set `really_ai_written`, then `detector_score` (null on a day without the `detector` rule), then work out `policy_says` with the rules, then set `deserves_referral`.
5. Shuffle with the seed and give each paper a random-looking id.

The rules read the content as plain data, with the courses dumped by `model_dump(mode="json")`, because `on_time` parses deadlines from strings. The line the player reads for each rule is `RULE_TEXTS` in `rules.py`.

At startup, `check_content` stops the service, naming the day, when the content cannot fill a day that needs generated papers: a missing content file, a fragment over 40 words, fewer than 100 fragment words for each generated paper the day and every earlier day can have, no course with an assignment that day, a word limit of 300 or less, fewer roster students outside the stories than generated papers the day can have, or fewer of them with an S-412xx ID whose last two digits differ than the day's `roster_typo` papers.

### The detector

`detector_score` is a number from 0 to 100, or null on a day without the `detector` rule (Days 0 to 2) and on Lena's scholarship-loss notice. There is no separate detector module: `pick_detector_score` in `generator.py` scores a generated paper, using a formality value from 0 to 1 drawn with the seed and never stored.

| Paper | Score |
| --- | --- |
| Generated human | `5 + 80 * formality`, plus or minus up to 3, kept within 0 to 100. A `policy_gets_right` paper is capped at 79. |
| Generated AI, `generation_2_ai` (Days 4 and 5) | 3 to 30, with no noise. It has no listed phrase, only one to three soft tells. |
| Story paper | Hand-set in its story file, such as Mei's 91 and Gus's 6 |

No AI paper is generated before Day 4: the earlier ones are story papers. The ranges overlap, so no score alone gives the answer. Every `policy_gets_right` paper scores below 80, and the only other generated human, `roster_typo`, comes on Day 1, before the detector. So the detector flags only story papers: Mei and Lena on Day 3, and Mei's appeal on Day 4. The daily numbers are in [game-design.md](game-design.md#how-the-policy-decays), and `submission-service/tests/test_daily_numbers.py` checks them against the real story and generated papers.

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
    clue: Her Day 1 paper has the same style and was written before any AI policy.   # checked by a content test, never sent to game-web
    paper:                          # what the player sees
      kind: essay
      student: Mei Chen
      student_id: S-41402
      is_staff: false
      course: DBS 210
      submitted: 2026-12-09T16:12:00
      word_count: 644
      detector_score: 91
      references: []
      excerpt: |
        Normalization reduces redundancy; however, it can increase
        the cost of joins.
    answer_key:                     # what the player must never see
      really_ai_written: false
      deserves_referral: false
      policy_says: {decision: referred, reason: detector}   # a test checks the rules agree
      grievance: "Formal English is not a crime. It's her third language."
      if_graded_set_flags: [saved_mei, mei_graded]
      if_referred_set_flags: [mei_referred]
  - id: mei-day-4-appeal
    day: 4
    role: consequence
    appears_only_if_flags: [mei_referred]    # her appeal
    # clue, paper with kind: appeal, and answer_key as above
```

To add a story's papers, add one YAML file, put its students on the roster, and take as many generated papers off those days in `week.yaml`, so each day keeps its total. No Python changes, except an epilogue line for the ending screen, which goes in `endings.py`.

## 5. Front end

- Server-rendered Jinja pages. htmx swaps fragments. game-web returns HTML. submission-service returns JSON.
- htmx is configured with a `<meta name="htmx-config">` tag so it adds no inline styles and evaluates no code. Templates have no inline `style` or event attributes.
- A small handler shows an error on screen when a response is 4xx or 5xx or the server cannot be reached, and clears it after the next successful request.
- One small `game.js` for the error handler, the shift clock, the typewriter effect, the printing, and the desk's dragging and view switch.
- Put `data-typewriter` on the complete memo text. game.js adds keyboard focus and button semantics; click, Enter or Space reveals the full text. Reduced motion leaves it complete immediately.
- Put `data-print-animation` on the printout wrapper, and include a child button with `data-skip-print` so the player can finish the animation early. The wrapper moves from `data-state="printing"` to `data-state="printed"` after 2 seconds or when skipped. Reduced motion moves it straight to `printed`; without the skip button, the animation is disabled. Swapped htmx content receives the same effects. The memo and print markup in #22 and #31 must follow these hooks.
- The desk is `data-desk` on the part of the page below the monitor. `GET /run?paper=<id>` prints a paper that is still in the inbox, so no state is stored and only one is ever out. `data-paper` is the printout and `data-stamp-mat` the mat. game.js turns the stamps off until the paper is on the mat, by dragging it or with the `data-move-to-mat` button, so without the script a paper can still be stamped. `data-seconds-left` is a clock that counts down, and `data-when-time-is-up` on it is the page to ask for at 0. It shows minutes and seconds. `data-view-button` sets `data-view` on the body to `both`, `monitor` or `paper`.
- After a stamp, the player goes to `GET /run?stamped=<id>`, which drops that paper on the pile and shows a notice if the stamp broke the policy. The notice names what the policy says about a paper already stamped, never the truth about it, and an id not yet stamped shows nothing.
- The desk's links and forms use `hx-boost` without a new address, so printing and stamping swap the page in place and a reload never prints or announces anything again. `hx-preserve` keeps the rulebook and the filing cabinet open through a swap, until a stamp changes what the cabinet holds. `hx-sync` ignores a click while another is being answered, so a notice is never lost. The stamp's form waits 500 ms before the swap, so the player sees the ink, and game.js turns the stamps off as soon as one is accepted.
- Vendored under `game-web/static/`, pinned, no CDN: htmx and the typewriter font for the papers. The computer uses the system's Tahoma-style font, which we may not ship.
- A hand-written stylesheet with the color palette as CSS variables.
- Jinja escapes all text, including uploaded texts.

## 6. Dependencies

| Group | Packages | What each is for |
| --- | --- | --- |
| game-web | Flask | The web framework |
| | gunicorn | Production server |
| | pymongo | MongoDB access |
| | requests | Calls to submission-service |
| | pydantic | Checks uploaded files |
| submission-service | Flask, gunicorn | Web framework and production server |
| | pydantic | Checks the content files |
| | PyYAML | Reads the content files |
| Tests | pytest, pytest-cov, mongomock, responses | See [testing.md](testing.md) |
| Tooling | black, pylint | Formatting and linting, as the course requires |
| Front end | htmx, a typewriter font | Fewer lines of JavaScript, and the papers' look |

## 7. Repo layout

```
game-web/
  app/
    __init__.py            create the app
    login.py               accounts, sign-in, login_required
    players.py             home page, campus map, profile, character, stats, reset story
    story_run.py           the routes for a story run
    scoring.py             the three scoring functions
    clock.py               the time now, and the seconds left until a stored time
    report.py              what the report card says about the day
    desk.py                what the desk shows: inbox, printout, pile, cabinet, notice
    labels.py              the stamps' and reasons' names, as the player reads them
    endings.py             pick the ending and its epilogue lines
    leaderboard.py
    mailroom_client.py     calls submission-service
    packs.py               writing, uploading, listing, downloading and deleting packs
    lounges.py             the Peer Review page, its pack upload, and the Lounge routes
  templates/
    base.html              the monitor, its one window and the taskbar every page shares
    parts.html             macros for windows, messages and the Lounge's cards and buttons
    run_macros.html        macros for the story's pages
    ...                    one template for each page, and the small pieces htmx swaps
  static/
    game.css               the whole look, see How the look is built in game-design.md
    game.js                the error box, the clocks, the typewriter, the printing and the desk
    htmx.min.js
    example-pack.json      the example pack file Peer Review links to
    icons/                 small pixel icons, one SVG each
    fonts/                 the paper and LED fonts, each with its license
  tests/                   pytest tests, the JavaScript test test_game_js.mjs, and fixtures/
  Dockerfile
  .dockerignore            what stays out of the image
  requirements.txt         what the service needs to run
  requirements-dev.txt     adds the test and lint tools
  pytest.ini
submission-service/
  app/
    __init__.py
    routes.py
    content.py             pydantic models; reads and checks content/
    rules.py               one function per rule name
    generator.py           builds a day's batch, generated papers and their detector scores
  content/                 see section 4
  tests/                   pytest tests and fixtures/
  Dockerfile
  .dockerignore            what stays out of the image
  requirements.txt         what the service needs to run
  requirements-dev.txt     adds the test and lint tools
  pytest.ini
docker-compose.yml          local only
mongo-init/                 creates the local app user
infra/aws.yml               the AWS template: every part of production
infra/create-stack.sh       creates or updates the stack, see deployment.md
.env.example                dummy values that run the game locally as they are
pyproject.toml              black, pylint and pytest settings
.github/workflows/game-web.yml
.github/workflows/submission-service.yml
.github/CODEOWNERS, .github/pull_request_template.md, .github/ISSUE_TEMPLATE/
.githooks/commit-msg        rejects multi-line commit messages
.guard/, tests/             the guard hook, the setup check and their tests
CLAUDE.md, AGENTS.md, .github/copilot-instructions.md   agent instructions
humans.md                   for teammates who supervise agents
docs/                       these docs, and screenshots in docs/look/
ai/decisions.md
ai/report.md
ai/transcripts/             saved agent sessions, never edited
```

The instructor's files are never edited or removed: `.automations/`, `.claude/settings.json`, `.cursor/hooks.json`, `.codex/hooks.json`, `.github/hooks/`, `.github/workflows/event-logger.yml`.

## 8. Who builds what, and in what order

| Person | Owns |
| --- | --- |
| A | submission-service: rules, generator, detector, content loader, routes |
| B | game-web story: sign-in, players and stats, story run, scoring, endings, leaderboard |
| C | Templates, stylesheet, sprites, and writing the story files, memos, near-misses and epilogues |
| D (Matthew) | Dockerfiles, the compose file, the AWS template, both workflows, README |
| E | Lounges and uploads |

1. Agree the response shape of `POST /api/batches`. Everyone codes against it.
2. A and B work against that shape in parallel. B uses a fake submission-service in tests.
3. D gets a "hello" version of both services deployed early, so the pipeline is proven before features arrive.
4. C writes story files against the format in section 4.
5. E works in parallel once sign-in exists.

If time runs short, cut in this order: the leaderboard, the campus map and character creator (a plain menu instead), then Lounges.

## Course notes

[Flask and pymongo](https://knowledge.kitchen/content/courses/software-engineering/notes/flask-pymongo/).
