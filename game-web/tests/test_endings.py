"""Tests for endings, epilogues, the ending screen and finishing a run."""

import html
import json

import pytest
from flask import session

from app.endings import choose_ending, count_saved_students, write_epilogues
from app.story_run import finish_run, leave_report
from tests.run_helpers import (
    BATCH,
    BATCH_URL,
    advance,
    change_run,
    find_player,
    find_run,
    players_in_database,
    stamp_every_paper,
)

KEPT_LINES = [
    "Dana passed, barely, honestly.",
    "Mei finished top of the class. She still writes formally.",
    "Kai confessed to polishing Lena's paragraph with AI. Lena stayed.",
    "Gus graduated with honors. 5 papers, 0 written by Gus.",
]
REFERRED_LINES = [
    "Dana left school to work full-time.",
    "Mei transferred to another university.",
    "Lena lost her scholarship. Kai was never caught.",
    "Gus is now writing his own essays, badly.",
]
ENDED_RUN = {
    "stage": "ended",
    "day": 5,
    "ending": "tenured",
    "policy_score": 120,
    "students_wrongly_referred": 2,
    "flags": ["saved_dana", "mei_graded", "saved_mei"],
}
STATS_BEFORE = {
    "stats.stories_finished": 1,
    "stats.best_score": 90,
    "stats.endings_reached": {"fired": 1},
    "stats.students_saved": 1,
    "stats.students_wrongly_referred": 4,
}


def build_run(flags=None, patience=1, truth_ledger=1):
    """Build the fields an ending is chosen from; by default not fired and truthful."""
    return {"flags": flags or [], "patience": patience, "truth_ledger": truth_ledger}


def finish(client):
    """Ask to finish the run, as the ending screen's button does."""
    return client.post("/run/finish")


def set_stats(app, stats):
    """Set fields of Mei's stored player straight in the database."""
    players = app.config["MONGO_CLIENT"]["homework"]["players"]
    players.update_one({"username": "mei-chen"}, {"$set": stats})


@pytest.mark.parametrize(
    "run, ending",
    [
        (build_run(["referred_dean"], patience=0, truth_ledger=-3), "whistleblower"),
        (build_run(["saved_dana", "saved_mei"], patience=0), "fired"),
        (build_run(["saved_dana", "saved_mei"]), "tenured"),
        (build_run(["saved_dana", "saved_mei"], truth_ledger=0), "model_employee"),
        (build_run(["saved_dana"]), "model_employee"),
    ],
    ids=["dean_first", "fired_before_tenured", "tenured", "no_truth", "one_saved"],
)
def test_endings_are_checked_in_order(run, ending):
    assert choose_ending(run) == ending


def test_any_saved_flag_counts_as_a_saved_student():
    flags = ["saved_dana", "dana_graded", "saved_someone_new", "referred_dean"]

    assert count_saved_students(flags) == 2


def test_epilogues_without_referrals_keep_every_student():
    assert write_epilogues([], 5) == KEPT_LINES


def test_epilogues_after_every_referral():
    flags = ["dana_referred", "mei_referred", "lena_referred", "gus_referred"]

    assert write_epilogues(flags, 5) == REFERRED_LINES


def test_referring_both_loses_lena_her_scholarship_and_catches_kai():
    lena_and_kai = write_epilogues(["lena_referred", "kai_referred"], 5)[2]

    assert lena_and_kai == (
        "Lena lost her scholarship, and a hearing found Kai used AI on her work."
    )


def test_suspecting_kai_brings_a_hearing():
    lena_and_kai = write_epilogues(["kai_referred"], 5)[2]

    assert lena_and_kai == (
        "A hearing found Kai used AI on Lena's work. Lena kept her scholarship."
    )


def test_denial_of_lenas_scholarship_notice_saves_her():
    lena_and_kai = write_epilogues(["lena_referred", "saved_lena"], 5)[2]

    assert lena_and_kai == "Lena kept her scholarship. Kai was never caught."


def test_saving_lena_and_suspecting_kai_keeps_the_hearing_epilogue():
    flags = ["lena_referred", "kai_referred", "saved_lena"]

    lena_and_kai = write_epilogues(flags, 5)[2]

    assert lena_and_kai == (
        "A hearing found Kai used AI on Lena's work. Lena kept her scholarship."
    )


def test_grading_lena_alone_lets_kai_confess():
    # The flags the Day 3 content sets when both are graded.
    flags = ["saved_lena", "lena_graded", "kai_graded"]

    lena_and_kai = write_epilogues(flags, 5)[2]

    assert lena_and_kai == (
        "Kai confessed to polishing Lena's paragraph with AI. Lena stayed."
    )


def test_grading_lena_and_suspecting_kai_brings_the_hearing():
    flags = ["saved_lena", "lena_graded", "kai_referred"]

    lena_and_kai = write_epilogues(flags, 5)[2]

    assert lena_and_kai == (
        "A hearing found Kai used AI on Lena's work. Lena kept her scholarship."
    )


@pytest.mark.parametrize(
    "day, lines",
    [(1, []), (2, KEPT_LINES[:1]), (3, KEPT_LINES[:3]), (4, KEPT_LINES)],
)
def test_epilogues_only_cover_students_the_run_reached(day, lines):
    assert write_epilogues([], day) == lines


@pytest.mark.parametrize(
    "changes, ending",
    [
        (
            {"day": 5, "truth_ledger": 1, "flags": ["saved_dana", "saved_mei"]},
            "tenured",
        ),
        ({"day": 2, "patience": 0}, "fired"),
        ({"day": 4, "flags": ["referred_dean"]}, "whistleblower"),
        ({"day": 5}, "model_employee"),
    ],
    ids=["last_day", "patience_gone", "dean_referred", "last_day_plain"],
)
def test_the_report_leads_to_the_ending_when_the_run_is_over(
    app, client, run_at_shift, changes, ending
):
    change_run(app, {**changes, "stage": "report"})

    advance(client, changes["day"], "report")

    assert find_run(app) == {
        **run_at_shift,
        **changes,
        "stage": "ended",
        "ending": ending,
    }


@pytest.mark.usefixtures("run_at_shift")
def test_a_report_before_the_end_leads_to_the_next_day(app, client, submission_service):
    change_run(app, {"day": 4, "stage": "report"})
    submission_service.post(BATCH_URL, json=BATCH)

    advance(client, 4, "report")

    assert find_run(app)["stage"] == "memo"
    assert find_run(app)["day"] == 5


def test_the_ending_screen_shows_the_ending_and_four_epilogues(
    app, client, run_at_shift
):
    change_run(app, {**ENDED_RUN, "flags": ["dana_referred", "saved_mei"]})

    page = html.unescape(client.get("/run").text)

    assert "<h2>Tenured</h2>" in page
    assert "You worked the system without letting it work you." in page
    assert "Dana left school to work full-time." in page
    for line in KEPT_LINES[1:]:
        assert line in page
    for secret in (str(run_at_shift["seed"]), "saved_mei", "dana_referred"):
        assert secret not in page


@pytest.mark.usefixtures("run_at_shift")
def test_an_ending_before_any_choice_shows_no_epilogue_box(app, client):
    change_run(app, {**ENDED_RUN, "day": 1, "ending": "fired"})

    page = client.get("/run").text

    assert "<h2>Fired</h2>" in page
    assert "list-box" not in page


@pytest.mark.usefixtures("run_at_shift")
def test_finishing_adds_to_the_stats_and_clears_the_run(app, client):
    set_stats(app, STATS_BEFORE)
    change_run(app, ENDED_RUN)

    response = finish(client)

    player = find_player(app)
    assert response.headers["Location"] == "/"
    assert player["story_run"] is None
    assert player["stats"] == {
        "stories_finished": 2,
        "best_score": 120,
        "endings_reached": {"fired": 1, "tenured": 1},
        "students_saved": 3,
        "students_wrongly_referred": 6,
        "lounge_guesses": {"correct": 0, "total": 0},
    }


@pytest.mark.usefixtures("run_at_shift")
def test_finishing_makes_the_leaderboard_index(app, client):
    change_run(app, ENDED_RUN)

    finish(client)

    keys = [
        index["key"] for index in players_in_database(app).index_information().values()
    ]
    assert [("stats.best_score", -1), ("username", 1)] in keys


@pytest.mark.usefixtures("run_at_shift")
def test_finishing_keeps_a_higher_best_score(app, client):
    set_stats(app, {**STATS_BEFORE, "stats.best_score": 300})
    change_run(app, ENDED_RUN)

    finish(client)

    assert find_player(app)["stats"]["best_score"] == 300


@pytest.mark.usefixtures("run_at_shift")
def test_finishing_twice_counts_once(app, client):
    change_run(app, ENDED_RUN)

    finish(client)
    finish(client)

    assert find_player(app)["stats"]["stories_finished"] == 1


@pytest.mark.usefixtures("run_at_shift")
def test_a_new_ending_and_saved_flag_count_with_no_code_change(app, client):
    new_run = {**ENDED_RUN, "ending": "a_new_ending", "flags": ["saved_someone_new"]}
    change_run(app, new_run)

    finish(client)

    stats = find_player(app)["stats"]
    assert stats["endings_reached"] == {"a_new_ending": 1}
    assert stats["students_saved"] == 1


@pytest.mark.usefixtures("run_at_shift")
def test_a_new_story_counts_an_ending_left_unfinished(app, client, submission_service):
    change_run(app, ENDED_RUN)
    submission_service.post(BATCH_URL, json=BATCH)

    client.post("/run/start")

    player = find_player(app)
    assert player["stats"]["stories_finished"] == 1
    assert player["stats"]["endings_reached"] == {"tenured": 1}
    assert player["story_run"]["stage"] == "memo"
    assert player["story_run"]["day"] == 0


@pytest.mark.usefixtures("run_at_shift")
def test_an_ended_run_is_kept_when_the_submission_service_fails(
    app, client, submission_service
):
    change_run(app, ENDED_RUN)
    before = find_player(app)
    submission_service.post(BATCH_URL, status=500)

    response = client.post("/run/start")

    assert response.status_code == 502
    assert find_player(app) == before


@pytest.mark.usefixtures("run_at_shift")
def test_a_slow_start_does_not_replace_a_run_that_ended_meanwhile(
    app, client, submission_service
):
    change_run(app, {**ENDED_RUN, "stage": "report"})

    def end_the_run_during_fetch(_request):
        change_run(app, {"stage": "ended"})
        return 200, {}, json.dumps(BATCH)

    submission_service.add_callback("POST", BATCH_URL, end_the_run_during_fetch)

    client.post("/run/start")

    assert find_run(app)["stage"] == "ended"
    assert find_player(app)["stats"]["stories_finished"] == 0


@pytest.mark.usefixtures("run_at_shift")
def test_finishing_a_run_that_has_not_ended_changes_nothing(app, client):
    before = find_player(app)

    finish(client)

    assert find_player(app) == before


@pytest.mark.usefixtures("run_at_shift")
def test_a_slow_second_finish_counts_nothing(app, client):
    change_run(app, ENDED_RUN)
    ended = find_run(app)
    finish(client)

    with app.test_request_context():
        session["username"] = "mei-chen"
        finish_run(ended)

    assert find_player(app)["stats"]["stories_finished"] == 1


@pytest.mark.usefixtures("run_at_shift")
def test_a_slow_request_does_not_end_a_run_that_moved_on(app):
    change_run(app, {"stage": "report", "patience": 0})
    stale = find_run(app)
    change_run(app, {"stage": "memo", "day": 2})

    with app.test_request_context():
        session["username"] = "mei-chen"
        leave_report(stale)

    assert find_run(app) == {**stale, "stage": "memo", "day": 2}


@pytest.mark.parametrize(
    "changes",
    [{"patience": 0}, {"flags": ["referred_dean"]}],
    ids=["patience_gone", "dean_referred"],
)
@pytest.mark.usefixtures("run_at_shift")
def test_the_report_offers_the_ending_before_the_last_day(app, client, changes):
    stamp_every_paper(client, "referred")
    client.get("/run")
    change_run(app, changes)

    page = client.get("/run").text

    assert ">Ending</button>" in page
    assert ">Next day</button>" not in page
