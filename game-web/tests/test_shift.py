import html
import json
import re

import pytest
from flask import session
from responses.matchers import json_params_matcher

from app.story_run import end_shift, open_shop, stamp_paper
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
    "points_earned",
    "patience",
    "truth_ledger",
    "students_wrongly_referred",
)
FLAGS = {"if_graded_set_flags": ["mei_graded", "saved_mei"]}
FLAGS["if_referred_set_flags"] = ["mei_referred"]


def read_meters(app):
    run = find_run(app)
    return tuple(run[meter] for meter in METERS)


def read_stamps(app):
    papers = find_run(app)["papers_today"]
    return {paper["id"]: paper["your_stamp"] for paper in papers}


@pytest.mark.parametrize(
    "choice, meters",
    [
        (("Mei Chen", "graded"), (10, 10, 3, 1, 0)),
        (("Mei Chen", "referred"), (0, 0, 2, -2, 1)),
        (("Dana Okafor", "referred"), (10, 10, 3, -2, 1)),
        (("Dana Okafor", "graded"), (0, 0, 2, 1, 0)),
        (("Tom Reyes", "referred"), (10, 10, 3, 1, 0)),
        (("Gus Halloran", "graded"), (10, 10, 3, -1, 0)),
    ],
)
def test_stamp_changes_the_meters_and_that_paper_only(
    app, client, run_at_shift, choice, meters
):
    student, decision = choice
    response = stamp(client, student, decision)

    expected = {paper["id"]: None for paper in run_at_shift["papers_today"]}
    expected[PAPER_IDS[student]] = {"decision": decision}
    assert response.headers["Location"] == f"/run#{PAPER_IDS[student]}"
    assert read_meters(app) == meters
    assert read_stamps(app) == expected


@pytest.mark.parametrize("second", ["graded", "referred"])
def test_stamping_a_paper_twice_scores_once(app, client, run_at_shift, second):
    stamp(client, "Mei Chen", "graded")
    after_first = find_run(app)

    stamp(client, "Mei Chen", second)

    assert after_first != run_at_shift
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


@pytest.mark.parametrize("change", [end_shift, open_shop])
def test_a_slow_request_does_not_pull_the_run_back(app, run_at_shift, change):
    change_run(app, {"stage": "memo"})

    with app.test_request_context():
        session["username"] = "mei-chen"
        change(run_at_shift)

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


def test_shift_page_offers_stamps_until_a_paper_is_stamped(client, run_at_shift):
    stamp(client, "Mei Chen", "referred")

    page = client.get("/run").text

    articles = re.findall(r"<article.*?</article>", page, re.DOTALL)
    assert len(articles) == len(run_at_shift["papers_today"])
    for article in articles:
        is_stamped = f'id="{PAPER_IDS["Mei Chen"]}"' in article
        assert ('data-decision="referred">REFERRED</strong>' in article) == is_stamped
        assert ('name="decision" value="graded"' in article) != is_stamped
        assert ('name="decision" value="referred"' in article) != is_stamped


def test_shift_goes_on_until_every_paper_is_stamped(app, client, run_at_shift):
    for student in list(PAPER_IDS)[:-1]:
        stamp(client, student, "graded")
    client.get("/run")
    assert find_run(app)["stage"] == run_at_shift["stage"] == "shift"

    stamp(client, list(PAPER_IDS)[-1], "graded")

    page = client.get("/run", follow_redirects=True).text
    assert find_run(app)["stage"] == "report"
    assert "Report card" in page


def test_day_1_report_counts_what_the_policy_did(client, run_at_shift):
    stamp_every_paper(client)

    page = client.get("/run", follow_redirects=True).text

    assert run_at_shift["day"] == 1
    assert "The policy caught 0 of 1 AI papers today." in page
    assert "It flagged 2 innocent students." in page


def open_report(client):
    page = client.get("/run", follow_redirects=True).text
    return html.unescape(re.sub(r"</?(strong|li)[^>]*>", "", page))


def test_report_shows_the_day_and_the_meters(app, client, run_at_shift):
    stamp_every_paper(client, "referred")
    change_run(app, {"policy_score": 5})

    page = open_report(client)

    assert run_at_shift["day"] == 1
    assert "<h1>Day 1</h1>" in page
    assert "Policy score: 5\n" in page
    assert "Patience: 1\n" in page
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

    articles = open_report(client).split("<article")[1:]

    article = " ".join(next(text for text in articles if student in text).split())
    assert len(articles) == len(run_at_shift["papers_today"])
    assert f"<h2>{student}</h2>" in article
    assert f"Your stamp: {lines[0]} The policy: {lines[1]}" in article
    assert f"The truth: {lines[2]}" in article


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
    assert "It flagged 1 innocent student." in open_report(client)


def test_shop_comes_before_the_next_memo(app, client, run_at_shift):
    stamp_every_paper(client)
    report = open_report(client)

    advance(client, 1, "report")

    change_run(app, {"policy_score": 5})
    shop = client.get("/run").text
    assert run_at_shift["stage"] == "shift"
    assert 'name="stage" value="report"' in report
    assert 'name="stage" value="shop"' in shop
    assert "<h1>Day 1</h1>" in shop
    assert "Policy score: 5<" in shop


def test_leaving_the_shop_starts_the_next_day(
    app, client, run_at_shift, submission_service
):
    changes = {"stage": "shop", "flags": ["mei_graded"]}
    change_run(app, changes)
    order = {"day": 2, "flags": ["mei_graded"], "seed": run_at_shift["seed"]}
    tomorrow = {**BATCH, "memo": "AI policy v1."}
    matcher = json_params_matcher(order)
    submission_service.post(BATCH_URL, json=tomorrow, match=[matcher])

    advance(client, 1, "shop")

    morning = {"day": 2, "memo": "AI policy v1.", "papers_today": [], "stage": "memo"}
    assert find_run(app) == {**run_at_shift, **changes, **morning}


@pytest.mark.parametrize("stage", ["memo", "report", "shop"])
def test_an_old_tab_from_another_day_changes_nothing(app, client, run_at_shift, stage):
    change_run(app, {"day": 2, "stage": stage})

    advance(client, 1, stage)

    assert find_run(app) == {**run_at_shift, "day": 2, "stage": stage}


def test_a_double_click_on_the_report_does_not_skip_the_shop(app, client, run_at_shift):
    change_run(app, {"stage": "report"})

    advance(client, 1, "report")
    second = advance(client, 1, "report")

    assert second.headers["Location"] == "/run"
    assert find_run(app) == {**run_at_shift, "stage": "shop"}


@pytest.mark.parametrize("stage", ["shift", "report", "shop", "ended", "", "nonsense"])
def test_advancing_never_ends_a_shift(app, client, run_at_shift, stage):
    advance(client, 1, stage)

    assert find_run(app) == run_at_shift


def test_there_is_no_day_after_the_last(app, client, run_at_shift):
    change_run(app, {"day": 5})
    stamp_every_paper(client)
    client.get("/run")

    page = client.get("/run").text
    advance(client, 5, "report")

    assert run_at_shift["stage"] == "shift"
    assert "/run/advance" not in page
    assert find_run(app)["stage"] == "report"


def test_next_day_is_dropped_when_another_tab_moved_on(
    app, client, run_at_shift, submission_service
):
    change_run(app, {"stage": "shop"})
    newer_run = {**run_at_shift, "stage": "memo", "day": 2}

    def move_on_during_fetch(_request):
        replace_run(app, newer_run)
        return 200, {}, json.dumps(BATCH)

    submission_service.add_callback("POST", BATCH_URL, move_on_during_fetch)

    advance(client, 1, "shop")

    assert find_run(app) == newer_run


def test_run_stays_in_the_shop_when_the_mail_room_is_down(
    app, client, run_at_shift, submission_service
):
    change_run(app, {"stage": "shop"})
    submission_service.post(BATCH_URL, status=500)

    assert advance(client, 1, "shop").status_code == 502
    assert find_run(app) == {**run_at_shift, "stage": "shop"}


def test_shift_page_says_nothing_about_the_answers(client, run_at_shift):
    stamp(client, "Dana Okafor", "referred")

    page = html.unescape(client.get("/run").text)

    for paper in run_at_shift["papers_today"]:
        answer_key = paper["answer_key"]
        for secret in (*answer_key, answer_key["grievance"] or "grievance"):
            assert secret not in page
    for secret in (str(run_at_shift["seed"]), "truth", "Late", "Innocent"):
        assert secret not in page


def test_report_and_shop_hide_the_seed_and_the_flags(client, app, run_at_shift):
    change_run(app, {"papers_today.2.answer_key.if_graded_set_flags": ["saved_mei"]})
    stamp_every_paper(client)

    report = client.get("/run", follow_redirects=True).text
    advance(client, 1, "report")
    shop = client.get("/run").text

    assert find_run(app)["flags"] == ["saved_mei"]
    for page in (report, shop):
        for secret in (str(run_at_shift["seed"]), "saved_mei", "answer_key"):
            assert secret not in page


def test_a_player_stamps_only_their_own_papers(app, client, run_at_shift, sign_in):
    sign_in("gus-halloran")

    stamp(client, "Mei Chen", "graded")

    assert find_run(app) == run_at_shift
    assert find_run(app, "gus-halloran") is None
