"""Tests for the batch and rulebook endpoints."""

import pytest

from app import create_app

SEED = 8841203957
VALID_REQUEST = {"day": 1, "flags": [], "seed": SEED}
DAY_1_MEMO = "From the Office of the Dean.\nEvery paper must come from the roster."
DAY_1_PAPER_COUNT = 3
STAFF_EXEMPT = {"name": "staff_exempt", "text": "Staff papers are not reviewed."}
MY_COURSES = {"name": "my_courses", "text": "Review only papers for your own courses."}
ON_TIME = {
    "name": "on_time",
    "text": "Refer any paper submitted after the course deadline.",
}
ON_ROSTER = {
    "name": "on_roster",
    "text": "Refer any paper from a student who is not on the roster.",
}
WORD_LIMIT = {
    "name": "word_limit",
    "text": "Refer any paper over the course word limit.",
}


@pytest.fixture(name="empty_client")
def make_empty_client(tmp_path, monkeypatch):
    """Return a test client for an app with no content."""
    monkeypatch.setattr("app.content.CONTENT_DIRECTORY", tmp_path)

    return create_app({"TESTING": True}).test_client()


def test_batch_has_the_day_memo_and_papers(content_client):
    response = content_client.post("/api/batches", json=VALID_REQUEST)

    assert response.status_code == 200
    assert response.json["day"] == 1
    assert response.json["memo"] == DAY_1_MEMO
    assert len(response.json["papers"]) == DAY_1_PAPER_COUNT


def test_same_batch_request_gives_the_same_response(content_client):
    first = content_client.post("/api/batches", json=VALID_REQUEST)
    second = content_client.post("/api/batches", json=VALID_REQUEST)

    assert first.json == second.json


def test_batch_never_shows_the_seed(content_client):
    response = content_client.post("/api/batches", json=VALID_REQUEST)

    assert response.status_code == 200
    assert str(SEED) not in response.get_data(as_text=True)


@pytest.mark.parametrize(
    "request_options",
    [
        {"json": {"day": 1, "flags": []}},
        {"json": {**VALID_REQUEST, "player": "dana"}},
        {"json": {**VALID_REQUEST, "day": -1}},
        {"json": {**VALID_REQUEST, "day": 6}},
        {"json": {**VALID_REQUEST, "day": True}},
        {"json": {**VALID_REQUEST, "day": "1"}},
        {"json": {**VALID_REQUEST, "seed": "8841"}},
        {"json": {**VALID_REQUEST, "flags": "x"}},
        {"json": {**VALID_REQUEST, "flags": [1]}},
        {"data": "day=1", "content_type": "text/plain"},
        {"json": [VALID_REQUEST]},
    ],
    ids=[
        "missing_key",
        "extra_key",
        "day_below_0",
        "day_above_5",
        "day_true",
        "day_string",
        "seed_string",
        "flags_string",
        "flags_not_strings",
        "not_json",
        "json_list",
    ],
)
def test_invalid_batch_request_gets_400(content_client, request_options):
    response = content_client.post("/api/batches", **request_options)

    assert response.status_code == 400
    assert response.json == {"error": "invalid request"}


@pytest.mark.parametrize(
    "client_name, day",
    [("content_client", 2), ("empty_client", 1)],
    ids=["day_without_content", "no_content_at_all"],
)
def test_day_without_content_gets_404(request, client_name, day):
    test_client = request.getfixturevalue(client_name)

    batch = test_client.post("/api/batches", json={**VALID_REQUEST, "day": day})
    rulebook = test_client.get(f"/api/rulebook/{day}")

    assert batch.status_code == 404
    assert batch.json == {"error": "not found"}
    assert rulebook.status_code == 404
    assert rulebook.json == {"error": "not found"}


@pytest.mark.parametrize(
    "day, rules",
    [
        (0, [STAFF_EXEMPT, MY_COURSES, ON_TIME]),
        (1, [STAFF_EXEMPT, MY_COURSES, ON_TIME, ON_ROSTER, WORD_LIMIT]),
    ],
    ids=["day_0", "day_1"],
)
def test_rulebook_lists_the_rules_in_run_order(content_client, day, rules):
    response = content_client.get(f"/api/rulebook/{day}")

    assert response.status_code == 200
    assert response.json == {"day": day, "rules": rules}


@pytest.mark.parametrize("day", ["6", "-1"])
def test_rulebook_outside_the_week_gets_404(content_client, day):
    response = content_client.get(f"/api/rulebook/{day}")

    assert response.status_code == 404
