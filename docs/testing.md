# Testing

Each custom subsystem has its own `tests/` folder and its own `pytest.ini`. Each must reach 100% coverage, measured with `--cov=app` so test files do not count, and enforced with `--cov-fail-under=100` in its workflow. The game-web JavaScript tests enforce 100% line, branch and function coverage for `static/game.js` with Node's built-in test coverage.

A good test fails when the behavior is wrong. Coverage alone proves nothing.

## What a good test looks like

Short name that reads as a sentence. One behavior. The exact answer the design promises.

```python
import pytest

from app.scoring import policy_points, truth_change


@pytest.mark.parametrize(
    "stamp, policy_says, points",
    [
        ({"decision": "graded"}, {"decision": "graded", "reason": None}, 10),
        ({"decision": "referred"}, {"decision": "referred", "reason": "late"}, 10),
        ({"decision": "graded"}, {"decision": "referred", "reason": "late"}, 0),
    ],
    ids=["graded_right", "referred_right", "defied_policy"],
)
def test_policy_points(stamp, policy_says, points):
    assert policy_points(stamp, policy_says) == points


def test_human_referral_loses_two():
    assert truth_change(decision="referred", deserves_referral=False) == -2
```

A test of a route sets up the world with a fixture, does the thing, and checks what the player would see:

```python
def test_double_stamp_scores_once(client, run_with_one_paper):
    stamp = {"paper": run_with_one_paper, "decision": "graded"}

    client.post("/run/stamp", data=stamp)
    client.post("/run/stamp", data=stamp)

    assert current_score(client) == 10
```

## What a bad test looks like

```python
def test_scoring():
    result = policy_points({"decision": "graded"}, {"decision": "graded"})
    assert result is not None


def test_stamp_route(client):
    response = client.post("/run/stamp", data={"paper": "p1", "decision": "graded"})
    assert response.status_code == 200


def test_policy_points_uses_ten(monkeypatch):
    monkeypatch.setattr("app.scoring.policy_points", lambda *args: 10)
    assert policy_points({}, {}) == 10
```

The first passes for any answer. The second passes even if the stamp is lost. The third tests the fake it just made. None of them would fail if scoring broke.

## Before you finish

Break the code on purpose, such as changing `10` to `11`, and watch your test go red. Then put it back.

## Fakes

| Fake | Used for |
| --- | --- |
| mongomock | MongoDB in game-web tests |
| `responses` | Calls from game-web to submission-service |
| Flask's test client | Routes. Fake a signed-in player with the `sign_in` fixture, which creates the player and fills `client.session_transaction()` |

Fake only what we do not own: MongoDB and the network. Never patch our own functions to test other ones. Test our logic with plain data. Every test asserts something. Never print instead.

mongomock 4.3 hides a document past a TTL index's time when it is read, though it never deletes it. So to test our own check for an expired Lounge, drop the TTL index first, as MongoDB may delete up to a minute late. Test that the index exists, and let MongoDB do the deleting.

## Tests that must exist

### submission-service

- The same arguments give the same batch, and the batch is shuffled with opaque paper ids.
- `submission-service/tests/test_daily_numbers.py` checks the daily numbers in [game-design.md](game-design.md#how-the-policy-decays), AI papers caught and innocents flagged, against the real story and generated papers, for every combination of the flags that change a day's numbers.
- Story papers plus generated papers equal the day's total for every combination of flags.
- Each rule gives the right reason, the first broken rule wins, and staff papers are always graded.
- Detector scores overlap: some humans score below some AI papers on Days 4 and 5.
- Every paper the policy gets wrong has a clue.
- Every `policy_says` written in a story file equals what the rules compute.
- Every flag a paper needs is set by an earlier paper, and a paper with a consequence sets a flag on both stamps, except the Dean's paper.
- An invalid content file stops the service from starting.

### game-web

- Scoring for every combination of decision, `deserves_referral` and automatic stamp.
- The four endings, the order they are checked in, and the Dean ending.
- Finishing a story updates stats and creates the leaderboard index. Resetting a story leaves them alone, unless the run has reached its ending, which then counts once, as New story counts it. A new ending or `saved_*` flag counts with no code change.
- The ending screen shows an epilogue line only for the students whose choice the run reached.
- `best_score` is the higher of the old best and the finished run's policy score.
- Stamping or finishing twice changes things once.
- No response contains an answer key or the seed.
- A player can read and change only their own data.
- Only the host can start, advance, change the time of and close a Lounge, and Start waits until a guest is in. A host has one Lounge on at a time, and a finished one stays for its scores when they host again. A pick made after the text moved on loads the new page. A guest can leave, and someone not in a Lounge who opens its address is asked to join and sees only the pack's name, size and pace. A Lounge holds 10 guests. It closes by itself at the times in game-design.md, and a Lounge closed before it finishes adds nothing to the stats. No answer, and no guest's guess, appears in the Lounge HTML before the reveal. An unchanged `version` gets 204, a poll never reads a text body, and a new text sends `HX-Refresh`. A text is revealed by itself, once, when every guest has guessed or its time is up, and a guess after that time counts for nothing. Each pace gives the times in game-design.md, never over 5 minutes. A double More time or Less time changes the time once, and Less time never makes it longer.
- A pack over any limit, with an extra field or in the old `is_ai` format, is refused from the form and from a file, and the message names the first problem. The example file uploads. The biggest pack the limits allow saves from the form, downloads under the file limit and uploads again unchanged. The pack list shows only the player's own packs, with no text or answer, and reads no text body. Only the author can see, open a Lounge from, download or delete a pack, and a player has at most 5.
- The countdown in `game.js` counts to a deadline, catches up after a paused tab, never goes below 0, and runs a timer only while a clock has time left.
- Unstamped papers are graded automatically when the shift ends, with no points and no flags. Patience at 0 ends the shift.
- A wrong password and an unknown username get the same answer. Only a hash of the password is stored, and no page shows it or the session token.
- Sign-out ends the session on every device. A `POST` from another website is refused on every route.
- Every error page shows plain words in the game window.

## Course notes

[Unit testing](https://knowledge.kitchen/content/courses/software-engineering/notes/unit-testing/) and [software testing](https://knowledge.kitchen/content/courses/software-engineering/notes/software-testing/).
