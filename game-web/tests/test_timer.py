"""Tests for the shift timer, automatic stamps, patience and the clocks."""

import re
from datetime import timedelta

import pytest
from flask import session

from app.clock import count_seconds_left
from app.desk import build_desk
from app.story_run import end_shift
from tests.lounge_helpers import utc_now
from tests.run_helpers import (
    BATCH,
    BATCH_URL,
    PAPER_IDS,
    advance,
    answer_with_rulebook,
    change_run,
    find_run,
    stamp,
)

AUTOMATIC = {"decision": "graded", "is_automatic": True}


def set_time_left(app, **time_left):
    """Move the end of the shift so this much time is left."""
    change_run(app, {"shift_ends_at": utc_now() + timedelta(**time_left)})


def open_run(client):
    """Open the run page, following redirects, and return its HTML."""
    return client.get("/run", follow_redirects=True).text


def read_stamps(app):
    """List the stamp on each of today's papers, in their order."""
    return [paper["your_stamp"] for paper in find_run(app)["papers_today"]]


def read_clocks(page):
    """Return each clock on the page as its seconds left and the time it shows."""
    return re.findall(
        r'data-seconds-left="(\d+)"[^>]*><span data-clock-face>([\d:]+)<', page
    )


@pytest.mark.parametrize("day", [1, 2, 3, 4, 5])
def test_shift_lasts_two_minutes(app, client, run_at_shift, submission_service, day):
    change_run(app, {"day": day, "stage": "memo", "shift_ends_at": None})
    submission_service.post(BATCH_URL, json=BATCH)
    answer_with_rulebook(submission_service, day)

    advance(client, day, "memo")

    time_given = find_run(app)["shift_ends_at"] - utc_now()
    assert run_at_shift["stage"] == find_run(app)["stage"] == "shift"
    assert abs(time_given - timedelta(minutes=2)) < timedelta(seconds=5)


def test_day_0_has_no_time_limit(app, client, sign_in, submission_service):
    sign_in("mei-chen")
    submission_service.post(BATCH_URL, json=BATCH)
    client.post("/run/start")
    change_run(app, {"shift_ends_at": utc_now()})
    answer_with_rulebook(submission_service, 0)

    advance(client, 0, "memo")

    page = open_run(client)
    assert find_run(app)["shift_ends_at"] is None
    assert find_run(app)["stage"] == "shift"
    assert "No time limit" in page
    assert "data-seconds-left" not in page


def test_time_up_grades_the_rest_and_shows_the_report(app, client, run_at_shift):
    answer_key = run_at_shift["papers_today"][2]["answer_key"]
    change_run(
        app,
        {
            "patience": 5,
            "papers_today.2.answer_key": {
                **answer_key,
                "if_graded_set_flags": ["mei_graded"],
            },
        },
    )
    stamp(client, "Dana Okafor", "referred")
    set_time_left(app, seconds=-1)

    page = open_run(client)

    run = find_run(app)
    assert read_stamps(app) == [
        AUTOMATIC,
        {"decision": "referred"},
        AUTOMATIC,
        AUTOMATIC,
        AUTOMATIC,
    ]
    assert run["stage"] == "report"
    assert run["policy_score"] == 10
    assert run["flags"] == []
    assert run["patience"] == 3
    assert run["truth_ledger"] == -2 - 1 + 1 + 1 - 1
    assert '<span class="title-text">Report</span>' in page
    assert page.count("(automatic)") == 4


def test_a_stamp_after_time_is_up_does_not_count(app, client, run_at_shift):
    set_time_left(app, seconds=-1)

    response = stamp(client, "Mei Chen", "referred")

    assert run_at_shift["stage"] == "shift"
    assert response.headers["Location"] == "/run"
    open_run(client)
    assert read_stamps(app) == [AUTOMATIC] * 5


def test_shift_goes_on_while_there_is_time(app, client, run_at_shift):
    set_time_left(app, seconds=2)

    open_run(client)

    assert read_stamps(app) == [None] * len(run_at_shift["papers_today"])
    assert find_run(app)["stage"] == "shift"


def test_a_part_of_a_second_still_counts_as_time_left():
    assert count_seconds_left(utc_now() + timedelta(milliseconds=900)) == 1


def test_patience_at_zero_ends_the_shift(app, client, run_at_shift):
    change_run(app, {"patience": 1})
    response = stamp(client, "Dana Okafor", "graded")
    after_stamp = find_run(app)

    late = stamp(client, "Mei Chen", "graded")

    assert run_at_shift["stage"] == after_stamp["stage"] == "shift"
    assert find_run(app) == after_stamp
    assert late.headers["Location"] == "/run"
    page = client.get(response.headers["Location"], follow_redirects=True).text
    assert '<span class="title-text">Report</span>' in page
    assert "Dean: Dana Okafor should be" in page
    assert find_run(app)["policy_score"] == 0


@pytest.mark.parametrize("patience, at_the_end", [(1, 0), (3, 0), (4, 1)])
def test_automatic_stamps_never_take_patience_below_zero(
    app, client, run_at_shift, patience, at_the_end
):
    change_run(app, {"patience": patience})
    set_time_left(app, seconds=-1)

    page = open_run(client)

    assert len(run_at_shift["papers_today"]) == 5
    assert find_run(app)["patience"] == at_the_end
    assert f"Patience: {at_the_end}<" in page


def test_opening_an_ended_shift_again_changes_nothing(app, client, run_at_shift):
    set_time_left(app, seconds=-1)
    open_run(client)
    ended = find_run(app)

    open_run(client)

    assert ended["stage"] != run_at_shift["stage"]
    assert find_run(app) == ended


def test_two_requests_at_the_end_score_each_paper_once(app, client, run_at_shift):
    """The second one read the shift before the first one ended it."""
    set_time_left(app, seconds=-1)
    open_run(client)
    ended = find_run(app)

    with app.test_request_context():
        session["username"] = "mei-chen"
        end_shift(run_at_shift)

    assert ended["stage"] == "report"
    assert find_run(app) == ended


def test_taskbar_shows_the_meters_and_hides_the_truth(app, client, run_at_shift):
    change_run(app, {"patience": 2, "policy_score": 40, "truth_ledger": -77})

    page = open_run(client)

    assert run_at_shift["day"] == 1
    assert "Patience: 2<" in page
    assert "Policy score: 40<" in page
    assert "Truth ledger: ???<" in page
    assert "-77" not in page


def test_both_clocks_start_from_the_servers_time(app, client, run_at_shift):
    set_time_left(app, seconds=65)

    page = open_run(client)

    clocks = read_clocks(page)
    assert run_at_shift["stage"] == "shift"
    assert len(clocks) == 2 and clocks[0] == clocks[1]
    assert clocks[0] in [("65", "1:05"), ("64", "1:04")]
    assert page.count('data-when-time-is-up="/run"') == 2


def test_clocks_keep_the_notice_when_time_runs_out(client, run_at_shift):
    response = stamp(client, "Dana Okafor", "graded")

    page = client.get(response.headers["Location"]).text

    assert run_at_shift["stage"] == "shift"
    address = f'data-when-time-is-up="{response.headers["Location"]}"'
    assert page.count(address) == 2


def test_desk_counts_no_seconds_without_a_time_limit(run_at_shift):
    desk = build_desk({**run_at_shift, "shift_ends_at": None}, None, None)

    assert desk["seconds_left"] is None


def test_player_stamps_are_not_marked_automatic(client, run_at_shift):
    for student in PAPER_IDS:
        stamp(client, student, "referred")

    page = open_run(client)

    assert run_at_shift["day"] == 1
    assert '<span class="title-text">Report</span>' in page
    assert "(automatic)" not in page
