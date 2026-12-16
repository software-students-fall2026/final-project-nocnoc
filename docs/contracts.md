# Contracts

The shapes game-web and submission-service share. Both are built against this file. A change here needs a teammate's approval, like any other change, and a matching change to both fixtures.

The fixture `tests/fixtures/batch_day1.json` is the same file in both services. It is a full `POST /api/batches` response for Day 1. Its paper text is shorter than a real excerpt.

## Conventions

- JSON with `snake_case` keys. Every key is always present. A value that does not apply is `null` or `[]`, never a missing key.
- In-game times, such as when a paper was submitted, are ISO 8601 with no offset: `2026-12-08T00:11:00`. They are story times and read the same for every player, so they are never converted to the browser's time zone. Real moments, such as `shift_ends_at`, are UTC and stay inside game-web.
- Names match what the player sees, unless a technical convention already names the thing.

## `POST /api/batches`

Builds one day's memo and papers. The same request always gives the same response.

### Request

```json
{"day": 1, "flags": [], "seed": 8841203957}
```

| Key | Type | Meaning |
| --- | --- | --- |
| `day` | integer, 0 to 5 | The day to build |
| `flags` | list of strings | The run's flags at the start of the day |
| `seed` | integer | The run's seed. It never leaves the server side. |

An invalid request gets status 400. A day from 0 to 5 that the content does not cover yet gets status 404.

### Response

```json
{
  "day": 1,
  "memo": "From the Office of the Dean.\nEvery paper must now come from a student on your roster.",
  "papers": [
    {
      "id": "p7f3a9",
      "shown_to_player": {
        "kind": "essay",
        "student": "Mei Chen",
        "student_id": "S-41402",
        "is_staff": false,
        "course": "DBS 210",
        "submitted": "2026-12-07T16:12:00",
        "word_count": 588,
        "detector_score": null,
        "excerpt": "Normalization reduces redundancy; however, it can increase the cost of joins.",
        "references": []
      },
      "answer_key": {
        "policy_says": {"decision": "graded", "reason": null},
        "deserves_referral": false,
        "really_ai_written": false,
        "grievance": "Formal English is not a crime. It's her third language.",
        "if_graded_set_flags": [],
        "if_referred_set_flags": []
      }
    }
  ]
}
```

`memo` is plain text. Line breaks are `\n`, and an asterisk is a footnote mark, shown as it is.

`papers` is already shuffled. Its length is the day's total: 3, 5, 6, 7, 8 and 8 papers for Days 0 to 5.

#### A paper

| Key | Type | Meaning |
| --- | --- | --- |
| `id` | string | Opaque and random-looking. Says nothing about the paper. |
| `shown_to_player` | object | The only part of a paper the browser may see |
| `answer_key` | object | Never sent to the browser |

#### `shown_to_player`

| Key | Type | Meaning |
| --- | --- | --- |
| `kind` | string | A [kind](#kinds) |
| `student` | string | The name on the paper |
| `student_id` | string or `null` | Such as `S-41402`. `null` on a staff paper. |
| `is_staff` | boolean | A staff paper shows a Staff tag instead of a student ID |
| `course` | string | Course code, such as `DBS 210` |
| `submitted` | string | In-game time, ISO 8601 with seconds and no offset |
| `word_count` | integer | Length of the whole paper, not of the excerpt |
| `detector_score` | integer 0 to 100, or `null` | The AI likelihood. `null` before Day 3, when there is no detector yet, and on Lena's scholarship-loss notice. |
| `excerpt` | string | The words the desk shows: 60 to 100 for an essay. A form may be shorter. |
| `references` | list of strings | Cited titles, checked against the course library from Day 4. Usually `[]`. |

#### `answer_key`

| Key | Type | Meaning |
| --- | --- | --- |
| `policy_says` | object | `{"decision": ..., "reason": ...}`. `reason` is a [referral reason](#referral-reasons) when the decision is `referred`, and `null` when it is `graded`. |
| `deserves_referral` | boolean | The truth: written by AI or really broke a rule |
| `really_ai_written` | boolean | Counted on the report card |
| `grievance` | string or `null` | The memo shown on the report card if the player refers this paper. A string on every paper whose `deserves_referral` is false, and `null` on every paper whose `deserves_referral` is true. |
| `if_graded_set_flags` | list of [flags](#flags) | Added to the run's flags when the player stamps it `graded` |
| `if_referred_set_flags` | list of [flags](#flags) | Added to the run's flags when the player stamps it `referred` |

An automatic stamp at the end of a shift sets no flags.

## `GET /api/rulebook/<day>`

The rules in force on a day, as the player reads them, in the order they run. A day outside 0 to 5, or one the content does not cover yet, gets status 404.

```json
{
  "day": 1,
  "rules": [
    {"name": "staff_exempt", "text": "Staff papers are not reviewed."},
    {"name": "my_courses", "text": "Review only papers for your own courses."},
    {"name": "on_time", "text": "Refer any paper submitted after the course deadline."},
    {"name": "on_roster", "text": "Refer any paper from a student who is not on the roster."},
    {"name": "word_limit", "text": "Refer any paper over the course word limit."}
  ]
}
```

`name` is a [rule name](#rules-and-referral-reasons).

## Decisions

| Name | Stamp on an essay | Stamp on a form |
| --- | --- | --- |
| `graded` | GRADED | APPROVE |
| `referred` | REFERRED | DENY |

## Rules and referral reasons

The rules run in this order. The first rule a paper breaks gives the reason. `staff_exempt` answers `graded` at once for a staff paper.

| Rule name | From day | Referral reason | Shown to the player as |
| --- | --- | --- | --- |
| `staff_exempt` | 0 | none, answers `graded` | |
| `my_courses` | 0 | `not_my_course` | Not my course |
| `on_time` | 0 | `late` | Late |
| `on_roster` | 1 | `not_on_roster` | Not on roster |
| `word_limit` | 1 | `over_limit` | Over limit |
| `ai_phrase` | 2 | `ai_phrase` | AI phrase |
| `detector` | 3 | `detector` | Detector at 80% or more |
| `real_citations` | 4 | `fake_citation` | Fake citation |
| `form_rule` | 3 | `detector` | Detector at 80% or more |

`form_rule` replaces the others on a form: approve a withdrawal or a scholarship-loss notice, and deny an appeal whose `detector_score` is 80 or more. Forms first arrive on Day 3, so the rulebook lists `form_rule` from Day 3.

### Referral reasons

`not_my_course`, `late`, `not_on_roster`, `over_limit`, `ai_phrase`, `detector` and `fake_citation`.

A reason appears only in `policy_says`. The player's stamp carries no reason, so a REFERRED or DENY stamp matches whenever `policy_says` is `referred`.

## Kinds

| Kind | Stamped with |
| --- | --- |
| `essay` | GRADED or REFERRED |
| `withdrawal` | APPROVE or DENY |
| `appeal` | APPROVE or DENY |
| `scholarship_loss` | APPROVE or DENY |

## Flags

A flag is a lowercase string the player's stamps add to the run.

| Pattern | Set when | Read by |
| --- | --- | --- |
| `<name>_graded` | The player grades or approves that student's paper that has a consequence | submission-service, to pick later papers |
| `<name>_referred` | The player refers or denies that student's paper that has a consequence | submission-service, to pick later papers |
| `saved_<name>` | The player's stamp kept that student enrolled: grading Dana's Day 2, Mei's Day 3 or Lena's Day 3 paper, or denying Lena's Day 4 scholarship-loss notice. Approving Mei's appeal does not set it. | game-web, counted as a saved student |
| `referred_dean` | The player refers the Dean's paper | game-web, ends the run as Whistleblower |

Every paper with a consequence sets a flag on both stamps. The one exception is the Dean's paper: referring it ends the run, and grading it changes nothing later, so it sets only `referred_dean` and its name stays as the endings already use it.

The flags the stories use:

| Story | Flags |
| --- | --- |
| Dana | `dana_graded`, `dana_referred`, `saved_dana` |
| Mei | `mei_graded`, `mei_referred`, `saved_mei` |
| Lena and Kai | `lena_graded`, `lena_referred`, `saved_lena`, `kai_graded`, `kai_referred` |
| Gus | `gus_graded`, `gus_referred` |
| The Dean | `referred_dean` |

A story that needs a new flag adds it here, following the patterns above.

## Not sent to game-web

The course list, deadlines, word limits, roster and library stay in submission-service. The rules use them to work out `policy_says`, and no endpoint returns them, so the player never sees them. The player reads only the papers, the memos and the rulebook's lines.
