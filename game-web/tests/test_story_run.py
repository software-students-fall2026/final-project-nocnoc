"""Tests for starting a run, the memo, advancing and keeping secrets."""

import html
import json
import re
from unittest.mock import ANY

import pytest
import requests
from responses.matchers import json_params_matcher, request_kwargs_matcher

from tests.run_helpers import (
    BATCH,
    BATCH_URL,
    RULEBOOK_URL,
    RULES,
    advance,
    answer_with_rulebook,
    change_run,
    find_player,
    find_run,
    players_in_database,
    replace_run,
)

MAIL_ROOM_DOWN = "Mail room unavailable."
ENDED_RUN = {
    "seed": 1,
    "stage": "ended",
    "day": 5,
    "ending": "tenured",
    "flags": [],
    "policy_score": 0,
    "students_wrongly_referred": 0,
}


@pytest.fixture(name="run_at_memo")
def start_a_run(app, client, sign_in, submission_service):
    """Start a run for Mei and return it at the first memo."""
    sign_in("mei-chen")
    submission_service.post(BATCH_URL, json=BATCH)
    client.post("/run/start")
    submission_service.reset()

    return find_run(app)


def test_starting_creates_a_run_at_the_first_memo(
    app, client, sign_in, submission_service
):
    sign_in("mei-chen")
    submission_service.post(BATCH_URL, json=BATCH)

    response = client.post("/run/start")

    run = find_run(app)
    seed = run.pop("seed")
    run_id = run.pop("run_id")
    sent = json.loads(submission_service.calls[0].request.body)
    assert response.headers["Location"] == "/run"
    assert sent == {"day": 0, "flags": [], "seed": seed}
    assert re.fullmatch(r"[0-9a-f]{16}", run_id)
    assert run == {
        "day": 0,
        "ending": None,
        "filing_cabinet": [],
        "flags": [],
        "memo": BATCH["memo"],
        "papers_today": [],
        "patience": 5,
        "policy_score": 0,
        "rulebook": [],
        "shift_ends_at": None,
        "stage": "memo",
        "students_wrongly_referred": 0,
        "truth_ledger": 0,
    }


def test_starting_again_replaces_the_run_and_leaves_the_stats(
    app, client, run_at_memo, submission_service
):
    change_run(app, {"day": 3, "policy_score": 110, "flags": ["saved_dana"]})
    stats = find_player(app)["stats"]
    submission_service.post(BATCH_URL, json=BATCH)

    client.post("/run/start")

    run = find_run(app)
    assert run["seed"] != run_at_memo["seed"]
    assert run["run_id"] != run_at_memo["run_id"]
    assert run == {**run_at_memo, "seed": run["seed"], "run_id": run["run_id"]}
    assert find_player(app)["stats"] == stats


@pytest.mark.parametrize(
    "old_run",
    [None, {"seed": 1, "stage": "shift"}, ENDED_RUN],
    ids=["first", "replacing", "ended"],
)
def test_a_slow_start_does_not_replace_a_newer_run(
    app, client, sign_in, submission_service, old_run
):
    sign_in("mei-chen")
    replace_run(app, old_run)
    newer_run = {"seed": 2, "stage": "shift"}

    def start_newer_run_during_fetch(_request):
        replace_run(app, newer_run)
        return 200, {}, json.dumps(BATCH)

    submission_service.add_callback("POST", BATCH_URL, start_newer_run_during_fetch)

    client.post("/run/start")

    assert find_run(app) == newer_run


def test_memo_page_shows_the_day_and_the_memo(app, client, run_at_memo):
    change_run(app, {"day": 4})

    page = client.get("/run").text

    memo = html.escape(run_at_memo["memo"])
    assert '<span class="taskbar-place">Day 4</span>' in page
    assert f'<div class="memo" data-typewriter>{memo}</div>' in page
    assert '<form method="post" action="/run/advance">' in page
    assert '<input type="hidden" name="day" value="4">' in page
    assert '<input type="hidden" name="stage" value="memo">' in page


def test_advancing_stores_the_papers_for_the_day(
    app, client, run_at_memo, submission_service
):
    change_run(app, {"day": 2, "flags": ["mei_graded"]})
    order = {"day": 2, "flags": ["mei_graded"], "seed": run_at_memo["seed"]}
    matchers = [json_params_matcher(order), request_kwargs_matcher({"timeout": 5})]
    submission_service.post(BATCH_URL, json=BATCH, match=matchers)
    answer_with_rulebook(submission_service, 2)

    response = advance(client, 2, "memo")

    assert response.headers["Location"] == "/run"
    assert find_run(app) == {
        **run_at_memo,
        "day": 2,
        "flags": ["mei_graded"],
        "stage": "shift",
        "papers_today": [{**paper, "your_stamp": None} for paper in BATCH["papers"]],
        "rulebook": RULES,
        "shift_ends_at": ANY,
    }


def test_advancing_twice_changes_nothing(app, client, run_at_memo, submission_service):
    submission_service.post(BATCH_URL, json=BATCH)
    answer_with_rulebook(submission_service, 0)
    advance(client, 0, "memo")
    change_run(app, {"papers_today.0.your_stamp": {"decision": "graded"}})
    after_first = find_run(app)

    advance(client, 0, "memo")

    assert run_at_memo["stage"] == "memo"
    assert find_run(app) == after_first
    assert len(submission_service.calls) == 2


@pytest.mark.parametrize(
    "change",
    [{"seed": 1}, {"day": 1}, {"stage": "shift"}],
    ids=["seed", "day", "stage"],
)
def test_papers_are_dropped_when_another_tab_changed_the_run(
    app, client, run_at_memo, submission_service, change
):
    def change_run_during_fetch(_request):
        change_run(app, change)
        return 200, {}, json.dumps(BATCH)

    submission_service.add_callback("POST", BATCH_URL, change_run_during_fetch)
    answer_with_rulebook(submission_service, 0)

    advance(client, 0, "memo")

    assert find_run(app) == {**run_at_memo, **change}


def find_secrets(run):
    """Collect the strings that no response may contain.

    The seed, the answer key's field names and flags, and each grievance.
    """
    secrets = {str(run["seed"]), "answer_key", "your_stamp"}
    for paper in run["papers_today"]:
        answer_key = paper["answer_key"]
        secrets |= {*answer_key}
        secrets |= {*answer_key["if_graded_set_flags"]}
        secrets |= {*answer_key["if_referred_set_flags"]}
        secrets.add(answer_key["grievance"] or "grievance")

    return secrets


def test_no_response_holds_the_seed_or_an_answer_key(
    app, client, sign_in, submission_service
):
    sign_in("mei-chen")
    submission_service.post(BATCH_URL, json=BATCH)
    answer_with_rulebook(submission_service, 0)

    responses = [
        client.post("/run/start"),
        client.get("/"),
        client.get("/run"),
        advance(client, 0, "memo"),
        client.get("/run"),
        client.get("/"),
    ]
    with client.session_transaction() as session:
        cookie_fields = set(session)

    secrets = find_secrets(find_run(app))
    assert len(find_run(app)["papers_today"]) == len(BATCH["papers"])
    assert cookie_fields == {"username", "session_token"}
    for response in responses:
        sent = html.unescape(f"{response.headers}{response.text}")
        assert not [secret for secret in secrets if secret in sent]


def test_a_player_reaches_only_their_own_run(
    app, client, run_at_memo, sign_in, submission_service
):
    sign_in("gus-halloran")
    submission_service.post(BATCH_URL, json=BATCH)
    answer_with_rulebook(submission_service, 0)
    someone_else = {"username": "mei-chen"}
    advance_form = {**someone_else, "day": 0, "stage": "memo"}

    page = client.get("/run", query_string=someone_else)
    client.post("/run/advance", data=advance_form, query_string=someone_else)
    assert page.headers["Location"] == "/"
    assert find_run(app, "gus-halloran") is None

    client.post("/run/start", data=someone_else, query_string=someone_else)
    same_seed = {"$set": {"story_run.seed": run_at_memo["seed"]}}
    players_in_database(app).update_one({"username": "gus-halloran"}, same_seed)
    client.post("/run/advance", data=advance_form, query_string=someone_else)
    assert find_run(app, "gus-halloran")["stage"] == "shift"
    assert find_run(app) == run_at_memo


@pytest.mark.parametrize(
    "reply",
    [
        {"body": requests.ConnectionError("refused")},
        {"body": requests.Timeout("too slow")},
        {"status": 500, "json": BATCH},
        {"body": "not json"},
    ],
    ids=["unreachable", "slow", "broken", "not_json"],
)
def test_run_is_unchanged_when_the_submission_service_fails(
    app, client, run_at_memo, submission_service, reply
):
    submission_service.post(BATCH_URL, **reply)

    for path in ("/run/start", "/run/advance"):
        response = client.post(path, data={"day": 0, "stage": "memo"})
        assert response.status_code == 502, path
        assert MAIL_ROOM_DOWN in response.text, path
        assert find_run(app) == run_at_memo, path


def test_home_offers_to_start_a_story(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/").text

    assert '<form method="post" action="/run/start">' in page
    assert "Replaces your story" not in page


def test_home_offers_to_continue_an_unfinished_story(client, run_at_memo):
    page = client.get("/").text

    assert run_at_memo["ending"] is None
    assert '<a class="button menu-item" href="/map" data-default="true">' in page
    assert "Replaces your story" in page


def test_shift_does_not_start_without_its_rulebook(
    app, client, run_at_memo, submission_service
):
    submission_service.post(BATCH_URL, json=BATCH)
    submission_service.get(RULEBOOK_URL.format(day=0), status=500)

    assert advance(client, 0, "memo").status_code == 502
    assert find_run(app) == run_at_memo
