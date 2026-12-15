import html
import json
from pathlib import Path

import pytest
import requests
from responses.matchers import json_params_matcher, request_kwargs_matcher

BATCH_URL = "http://submission-service:8000/api/batches"
BATCH = json.loads((Path(__file__).parent / "fixtures/batch_day1.json").read_text())
MAIL_ROOM_DOWN = "The mail room is not answering. Wait a moment and try again!"


def players_in_database(app):
    return app.config["MONGO_CLIENT"]["homework"]["players"]


def find_player(app, username="mei-chen"):
    return players_in_database(app).find_one({"username": username}, {"_id": 0})


def find_run(app, username="mei-chen"):
    return find_player(app, username)["story_run"]


def change_run(app, changes):
    fields = {f"story_run.{name}": value for name, value in changes.items()}
    players_in_database(app).update_one({"username": "mei-chen"}, {"$set": fields})


def replace_run(app, run):
    change = {"$set": {"story_run": run}}
    players_in_database(app).update_one({"username": "mei-chen"}, change)


@pytest.fixture(name="run_at_memo")
def start_a_run(app, client, sign_in, submission_service):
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
    sent = json.loads(submission_service.calls[0].request.body)
    assert response.headers["Location"] == "/run"
    assert sent == {"day": 0, "flags": [], "seed": seed}
    assert run == {
        "baskets_bought": 0,
        "day": 0,
        "ending": None,
        "filing_cabinet": [],
        "flags": [],
        "memo": BATCH["memo"],
        "papers_today": [],
        "patience": 3,
        "points_earned": 0,
        "policy_score": 0,
        "shift_ends_at": None,
        "stage": "memo",
        "students_wrongly_referred": 0,
        "truth_ledger": 0,
        "upgrades": [],
    }


def test_starting_again_replaces_the_run_and_leaves_the_stats(
    app, client, run_at_memo, submission_service
):
    change_run(app, {"day": 3, "points_earned": 110, "flags": ["saved_dana"]})
    stats = find_player(app)["stats"]
    submission_service.post(BATCH_URL, json=BATCH)

    client.post("/run/start")

    run = find_run(app)
    assert run["seed"] != run_at_memo["seed"]
    assert run == {**run_at_memo, "seed": run["seed"]}
    assert find_player(app)["stats"] == stats


@pytest.mark.parametrize("old_run", [None, {"seed": 1}], ids=["first", "replacing"])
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
    assert "<h1>Day 4</h1>" in page
    assert f'<div class="memo" data-typewriter>{memo}</div>' in page
    assert '<form method="post" action="/run/advance">' in page


def test_advancing_stores_the_papers_for_the_day(
    app, client, run_at_memo, submission_service
):
    change_run(app, {"day": 2, "flags": ["mei_graded"]})
    order = {"day": 2, "flags": ["mei_graded"], "seed": run_at_memo["seed"]}
    matchers = [json_params_matcher(order), request_kwargs_matcher({"timeout": 5})]
    submission_service.post(BATCH_URL, json=BATCH, match=matchers)

    response = client.post("/run/advance")

    assert response.headers["Location"] == "/run"
    assert find_run(app) == {
        **run_at_memo,
        "day": 2,
        "flags": ["mei_graded"],
        "stage": "shift",
        "papers_today": [{**paper, "your_stamp": None} for paper in BATCH["papers"]],
    }


def test_advancing_twice_changes_nothing(app, client, run_at_memo, submission_service):
    submission_service.post(BATCH_URL, json=BATCH)
    client.post("/run/advance")
    change_run(app, {"papers_today.0.your_stamp": {"decision": "graded"}})
    after_first = find_run(app)

    client.post("/run/advance")

    assert run_at_memo["stage"] == "memo"
    assert find_run(app) == after_first
    assert len(submission_service.calls) == 1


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

    client.post("/run/advance")

    assert find_run(app) == {**run_at_memo, **change}


def test_shift_page_shows_every_paper(app, client, run_at_memo):
    change_run(app, {"day": 4, "stage": "shift", "papers_today": BATCH["papers"]})

    page = html.unescape(client.get("/run").text)

    assert run_at_memo["papers_today"] == []
    assert "<h1>Day 4</h1>" in page
    for paper in BATCH["papers"]:
        shown = paper["shown_to_player"]
        assert f"<h2>{shown['student']} ({shown['student_id']})</h2>" in page
        assert f"<li>Kind: {shown['kind']}</li>" in page
        assert f"<li>Course: {shown['course']}</li>" in page
        assert f"<li>Submitted: {shown['submitted']}</li>" in page
        assert f"<li>Word count: {shown['word_count']}</li>" in page
        assert f"<p>{shown['excerpt']}</p>" in page
    assert "Detector" not in page


def test_shift_page_shows_staff_detector_and_references(app, client, run_at_memo):
    shown = {
        **BATCH["papers"][0]["shown_to_player"],
        "student": "The Dean",
        "student_id": None,
        "is_staff": True,
        "detector_score": 0,
        "references": ["Joins in Practice"],
    }
    papers = [{**BATCH["papers"][0], "shown_to_player": shown}]
    change_run(app, {"stage": "shift", "papers_today": papers})

    page = client.get("/run").text

    assert run_at_memo["papers_today"] == []
    assert "<h2>The Dean (Staff)</h2>" in page
    assert "<li>Detector: 0%</li>" in page
    assert "<li>Reference: Joins in Practice</li>" in page


def find_secrets(run):
    secrets = {str(run["seed"]), "answer_key", "your_stamp"}
    for paper in run["papers_today"]:
        answer_key = paper["answer_key"]
        secrets |= {paper["id"], *answer_key}
        secrets |= {*answer_key["if_graded_set_flags"]}
        secrets |= {*answer_key["if_referred_set_flags"]}
        secrets.add(answer_key["grievance"] or "grievance")

    return secrets


def test_no_response_holds_the_seed_or_an_answer_key(
    app, client, sign_in, submission_service
):
    sign_in("mei-chen")
    submission_service.post(BATCH_URL, json=BATCH)

    responses = [
        client.post("/run/start"),
        client.get("/"),
        client.get("/run"),
        client.post("/run/advance"),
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
    someone_else = {"username": "mei-chen"}

    page = client.get("/run", query_string=someone_else)
    client.post("/run/advance", data=someone_else, query_string=someone_else)
    assert page.headers["Location"] == "/"
    assert find_run(app, "gus-halloran") is None

    client.post("/run/start", data=someone_else, query_string=someone_else)
    same_seed = {"$set": {"story_run.seed": run_at_memo["seed"]}}
    players_in_database(app).update_one({"username": "gus-halloran"}, same_seed)
    client.post("/run/advance", data=someone_else, query_string=someone_else)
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
        response = client.post(path)
        assert response.status_code == 502, path
        assert MAIL_ROOM_DOWN in response.text, path
        assert find_run(app) == run_at_memo, path


def test_home_offers_to_start_a_story(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/").text

    assert '<form method="post" action="/run/start">' in page
    assert "Continue your story" not in page


def test_home_offers_to_continue_an_unfinished_story(client, run_at_memo):
    page = client.get("/").text

    assert run_at_memo["ending"] is None
    assert '<a href="/run">Continue your story</a>' in page
    assert "A new story replaces the one you have not finished." in page
