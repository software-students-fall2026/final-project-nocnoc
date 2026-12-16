"""Tests for the shift: stamping, meters, flags, the report and next day."""

import html
import json
import re

import pytest
from flask import session
from responses.matchers import json_params_matcher

from app.story_run import end_shift, leave_report, leave_the_cut_shop, stamp_paper
from tests.run_helpers import (
    BATCH,
    BATCH_URL,
    PAPER_IDS,
    advance,
    change_run,
    find_run,
    replace_run,
    stamp,
    stamp_every_paper,
)

METERS = (
    "policy_score",
    "patience",
    "truth_ledger",
    "students_wrongly_referred",
)
FLAGS = {"if_graded_set_flags": ["mei_graded", "saved_mei"]}
FLAGS["if_referred_set_flags"] = ["mei_referred"]


def read_meters(app):
    """Return the run's meters, in the order METERS names them."""
    run = find_run(app)
    return tuple(run[meter] for meter in METERS)


def read_stamps(app):
    """Map each of today's papers, by id, to the stamp it got."""
    papers = find_run(app)["papers_today"]
    return {paper["id"]: paper["your_stamp"] for paper in papers}


@pytest.mark.parametrize(
    "choice, meters",
    [
        (("Mei Chen", "graded"), (10, 5, 1, 0)),
        (("Mei Chen", "referred"), (0, 4, -2, 1)),
        (("Dana Okafor", "referred"), (10, 5, -2, 1)),
        (("Dana Okafor", "graded"), (0, 4, 1, 0)),
        (("Tom Reyes", "referred"), (10, 5, 1, 0)),
        (("Gus Halloran", "graded"), (10, 5, -1, 0)),
    ],
)
def test_stamp_changes_the_meters_and_that_paper_only(
    app, client, run_at_shift, choice, meters
):
    student, decision = choice
    response = stamp(client, student, decision)

    expected = {paper["id"]: None for paper in run_at_shift["papers_today"]}
    expected[PAPER_IDS[student]] = {"decision": decision}
    assert response.headers["Location"] == f"/run?stamped={PAPER_IDS[student]}"
    assert read_meters(app) == meters
    assert read_stamps(app) == expected


@pytest.mark.parametrize("second", ["graded", "referred"])
def test_stamping_a_paper_twice_scores_once(app, client, run_at_shift, second):
    stamp(client, "Mei Chen", "graded")
    after_first = find_run(app)

    response = stamp(client, "Mei Chen", second)

    assert after_first != run_at_shift
    assert response.headers["Location"] == "/run"
    assert find_run(app) == after_first


def test_stamp_made_during_another_request_scores_once(app, client, run_at_shift):
    """The paper was read as unstamped, so only the update itself can refuse."""
    mei = run_at_shift["papers_today"][2]
    stamp(client, "Mei Chen", "graded")
    after_first = find_run(app)

    with app.test_request_context():
        session["username"] = "mei-chen"
        stamp_paper(run_at_shift, mei, {"decision": "referred"})

    assert find_run(app) == after_first


def test_a_slow_end_of_shift_does_not_pull_the_run_back(app, run_at_shift):
    change_run(app, {"stage": "memo"})

    with app.test_request_context():
        session["username"] = "mei-chen"
        end_shift(run_at_shift)

    assert find_run(app) == {**run_at_shift, "stage": "memo"}


def test_a_slow_next_day_does_not_pull_the_run_back(
    app, run_at_shift, submission_service
):
    change_run(app, {"stage": "memo"})
    submission_service.post(BATCH_URL, json=BATCH)

    with app.test_request_context():
        session["username"] = "mei-chen"
        leave_report(run_at_shift)

    assert find_run(app) == {**run_at_shift, "stage": "memo"}


@pytest.mark.parametrize(
    "decision, flags",
    [
        ("graded", ["mei_graded", "saved_mei"]),
        ("referred", ["mei_graded", "mei_referred"]),
    ],
)
def test_stamp_sets_the_flags_for_its_outcome(
    app, client, run_at_shift, decision, flags
):
    answer_key = {**run_at_shift["papers_today"][2]["answer_key"], **FLAGS}
    change_run(app, {"papers_today.2.answer_key": answer_key, "flags": ["mei_graded"]})

    stamp(client, "Mei Chen", decision)

    assert find_run(app)["flags"] == flags


@pytest.mark.parametrize(
    "form, status",
    [
        ({"paper": PAPER_IDS["Mei Chen"], "decision": "burned"}, 400),
        ({"paper": PAPER_IDS["Mei Chen"]}, 400),
        ({"paper": "p000000", "decision": "graded"}, 302),
        ({"decision": "graded"}, 302),
    ],
    ids=["unknown_decision", "no_decision", "unknown_paper", "no_paper"],
)
def test_a_form_we_did_not_make_changes_nothing(
    app, client, run_at_shift, form, status
):
    response = client.post("/run/stamp", data=form)

    assert response.status_code == status
    assert find_run(app) == run_at_shift


def test_no_stamp_counts_once_the_shift_is_over(app, client, run_at_shift):
    change_run(app, {"stage": "report"})

    stamp(client, "Mei Chen", "graded")

    assert find_run(app) == {**run_at_shift, "stage": "report"}


def test_stamping_without_a_run_goes_home(app, client, sign_in):
    sign_in("mei-chen")

    stamp(client, "Mei Chen", "graded")

    assert find_run(app) is None
    assert client.get("/run").headers["Location"] == "/"


def test_shift_goes_on_until_every_paper_is_stamped(app, client, run_at_shift):
    for student in list(PAPER_IDS)[:-1]:
        stamp(client, student, "graded")
    client.get("/run")
    assert find_run(app)["stage"] == run_at_shift["stage"] == "shift"

    stamp(client, list(PAPER_IDS)[-1], "graded")

    page = client.get("/run", follow_redirects=True).text
    assert find_run(app)["stage"] == "report"
    assert '<span class="title-text">Report</span>' in page


def test_day_1_report_counts_what_the_policy_did(client, run_at_shift):
    stamp_every_paper(client)

    page = client.get("/run", follow_redirects=True).text

    assert run_at_shift["day"] == 1
    assert "AI caught: 0 of 1" in page
    assert "Innocent flagged: 2" in page


def open_report(client):
    """Open the report with entities decoded and bold and list tags removed."""
    page = client.get("/run", follow_redirects=True).text
    return html.unescape(re.sub(r"</?(strong|li)[^>]*>", "", page))


def test_report_shows_the_day_and_the_meters(app, client, run_at_shift):
    stamp_every_paper(client, "referred")
    change_run(app, {"policy_score": 5})

    page = open_report(client)

    assert run_at_shift["day"] == 1
    assert '<span class="taskbar-place">Day 1</span>' in page
    assert "Policy score: 5\n" in page
    assert "Patience: 3\n" in page
    assert "Truth ledger: -4\n" in page


@pytest.mark.parametrize(
    "student, decision, lines",
    [
        ("Mei Chen", "referred", ["REFERRED", "GRADED", "Innocent"]),
        ("Dana Okafor", "graded", ["GRADED", "REFERRED (Late)", "Innocent"]),
        ("Gus Halloran", "referred", ["REFERRED", "GRADED", "Written by AI"]),
    ],
)
def test_report_ties_the_truth_to_each_student(
    client, run_at_shift, student, decision, lines
):
    stamp_every_paper(client, decision)

    tbody = open_report(client).split("<tbody>")[1]
    rows = re.findall(r"<tr>(.*?)</tr>", tbody, re.DOTALL)

    papers = [" ".join(re.sub("<[^>]+>", " ", row).split()) for row in rows]
    assert len(papers) == len(run_at_shift["papers_today"])
    assert f"{student} {lines[0]} {lines[1]} {lines[2]}" in papers


def test_report_shows_the_grievance_of_each_wronged_student(client, run_at_shift):
    stamp_every_paper(client, "referred")

    page = open_report(client)

    keys = [paper["answer_key"] for paper in run_at_shift["papers_today"]]
    grievances = [key["grievance"] for key in keys if key["grievance"]]
    assert len(grievances) == page.count("Grievance: ") == 3
    for grievance in grievances:
        assert f"Grievance: {grievance}" in page


def test_report_counts_one_innocent_student_as_one(app, client, run_at_shift):
    policy_says = {"decision": "graded", "reason": None}
    change_run(app, {"papers_today.1.answer_key.policy_says": policy_says})
    stamp_every_paper(client)

    assert run_at_shift["papers_today"][1]["id"] == PAPER_IDS["Dana Okafor"]
    assert "Innocent flagged: 1" in open_report(client)


@pytest.mark.usefixtures("run_at_shift")
def test_the_report_offers_the_next_day(client):
    stamp_every_paper(client, "referred")

    report = open_report(client)

    assert 'name="stage" value="report"' in report
    assert ">Next day</button>" in report


def test_leaving_the_report_starts_the_next_day(
    app, client, run_at_shift, submission_service
):
    changes = {"stage": "report", "flags": ["mei_graded"]}
    change_run(app, changes)
    order = {"day": 2, "flags": ["mei_graded"], "seed": run_at_shift["seed"]}
    tomorrow = {**BATCH, "memo": "AI policy v1."}
    matcher = json_params_matcher(order)
    submission_service.post(BATCH_URL, json=tomorrow, match=[matcher])

    advance(client, 1, "report")

    morning = {"day": 2, "memo": "AI policy v1.", "papers_today": [], "stage": "memo"}
    filed = [{"day": 1, "memo": BATCH["memo"], "papers": []}]
    expected = {**run_at_shift, **changes, **morning, "filing_cabinet": filed}
    assert find_run(app) == expected


@pytest.mark.parametrize("stage", ["memo", "report"])
def test_an_old_tab_from_another_day_changes_nothing(app, client, run_at_shift, stage):
    change_run(app, {"day": 2, "stage": stage})

    advance(client, 1, stage)

    assert find_run(app) == {**run_at_shift, "day": 2, "stage": stage}


def test_a_double_click_on_the_report_starts_one_day(
    app, client, run_at_shift, submission_service
):
    change_run(app, {"stage": "report"})
    submission_service.post(BATCH_URL, json=BATCH)

    advance(client, 1, "report")
    second = advance(client, 1, "report")

    assert second.headers["Location"] == "/run"
    assert len(submission_service.calls) == 1
    assert find_run(app)["day"] == run_at_shift["day"] + 1


@pytest.mark.parametrize("stage", ["shift", "report", "ended", "", "nonsense"])
def test_advancing_never_ends_a_shift(app, client, run_at_shift, stage):
    advance(client, 1, stage)

    assert find_run(app) == run_at_shift


def test_the_last_report_leads_to_the_ending_not_the_next_day(
    app, client, run_at_shift
):
    change_run(app, {"day": 5})
    stamp_every_paper(client, "referred")
    client.get("/run")

    page = client.get("/run").text
    advance(client, 5, "report")

    assert run_at_shift["stage"] == "shift"
    assert ">Ending</button>" in page
    assert ">Next day</button>" not in page
    assert find_run(app)["stage"] == "ended"


def test_next_day_is_dropped_when_another_tab_moved_on(
    app, client, run_at_shift, submission_service
):
    change_run(app, {"stage": "report"})
    newer_run = {**run_at_shift, "stage": "memo", "day": 2}

    def move_on_during_fetch(_request):
        replace_run(app, newer_run)
        return 200, {}, json.dumps(BATCH)

    submission_service.add_callback("POST", BATCH_URL, move_on_during_fetch)

    advance(client, 1, "report")

    assert find_run(app) == newer_run


def test_run_stays_on_the_report_when_the_mail_room_is_down(
    app, client, run_at_shift, submission_service
):
    change_run(app, {"stage": "report"})
    submission_service.post(BATCH_URL, status=500)

    assert advance(client, 1, "report").status_code == 502
    assert find_run(app) == {**run_at_shift, "stage": "report"}


@pytest.mark.usefixtures("run_at_shift")
def test_a_run_saved_at_the_cut_shop_goes_back_to_its_report(app, client):
    stamp_every_paper(client, "referred")
    open_report(client)
    at_the_report = find_run(app)
    change_run(app, {"stage": "shop"})

    page = client.get("/run").text

    assert ">Next day</button>" in page
    assert find_run(app) == at_the_report


def test_a_run_another_tab_moved_off_the_cut_shop_stays_where_it_is(app, run_at_shift):
    change_run(app, {"stage": "shop"})
    stale = find_run(app)
    change_run(app, {"stage": "memo", "day": 2})

    with app.test_request_context():
        session["username"] = "mei-chen"
        leave_the_cut_shop(stale)

    assert find_run(app) == {**run_at_shift, "stage": "memo", "day": 2}


def test_the_report_hides_the_seed_and_the_flags(client, app, run_at_shift):
    change_run(app, {"papers_today.2.answer_key.if_graded_set_flags": ["saved_mei"]})
    stamp_every_paper(client)

    report = client.get("/run", follow_redirects=True).text

    assert find_run(app)["flags"] == ["saved_mei"]
    for secret in (str(run_at_shift["seed"]), "saved_mei", "answer_key"):
        assert secret not in report


def test_a_player_stamps_only_their_own_papers(app, client, run_at_shift, sign_in):
    sign_in("gus-halloran")

    stamp(client, "Mei Chen", "graded")

    assert find_run(app) == run_at_shift
    assert find_run(app, "gus-halloran") is None
