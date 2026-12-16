"""Shared fixtures: the app, a client, signing in, a fake submission service."""

import re

import mongomock
import pytest
import responses

from app import create_app
from app.login import DATABASE, new_player
from tests.lounge_helpers import join, open_lounge
from tests.run_helpers import (
    BATCH,
    BATCH_URL,
    advance,
    answer_with_rulebook,
    change_run,
    find_run,
)

INLINE_ATTRIBUTE = re.compile(
    r"""
    <[a-z]                              # an opening tag
    (?:[^>"']|"[^"]*"|'[^']*')*         # what comes before, skipping quoted values
    (?<=[\s"'/])                        # the end of the tag name or last attribute
    (style|on[a-z]+)                    # style, or an event such as onclick
    \s*=
    """,
    re.VERBOSE | re.IGNORECASE,
)


@pytest.fixture(name="app")
def make_app():
    """Build the app on an in-memory database, checking each page it renders."""
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "only-for-tests",
            "SUBMISSION_URL": "http://submission-service:8000",
            "MONGO_CLIENT": mongomock.MongoClient(),
        }
    )
    app.after_request(reject_inline_attributes)

    return app


@pytest.fixture(name="client")
def make_client(app):
    """Give the test a client that sends requests to the app."""
    return app.test_client()


@pytest.fixture(name="sign_in")
def make_sign_in(app, client):
    """Return a function that stores a new player and signs the client in."""

    def sign_in(username):
        token = f"token-for-{username}"
        player = {"username": username, "password_hash": "not-a-real-hash"}
        players = app.config["MONGO_CLIENT"][DATABASE]["players"]
        players.insert_one({**player, "session_token": token, **new_player()})
        with client.session_transaction() as session:
            session["username"] = username
            session["session_token"] = token

    return sign_in


@pytest.fixture(name="submission_service")
def fake_submission_service():
    """Fake the submission service; the test fails if a reply set up is unused."""
    with responses.RequestsMock(assert_all_requests_are_fired=True) as fake:
        yield fake


def reject_inline_attributes(response):
    """Check every page any test renders, because the CSP blocks inline attributes."""
    if response.mimetype == "text/html":
        found = INLINE_ATTRIBUTE.search(response.get_data(as_text=True))
        assert not found, f"Inline attribute in a page: {found.group()}"

    return response


@pytest.fixture(name="lounge_with_two_guests")
def make_lounge_with_two_guests(client, sign_in):
    """Seat Kai and Lena in a lounge Mei hosts; return its code, Mei signed in."""
    sign_in("mei-chen")
    code = open_lounge(client)
    for guest_name in ("kai-lee", "lena-park"):
        sign_in(guest_name)
        join(client, code)
    sign_in("mei-chen")

    return code


@pytest.fixture(name="run_at_shift")
def make_run_at_the_day_1_shift(app, client, sign_in, submission_service):
    """Start Mei's run, move it to the day 1 shift, and return it."""
    sign_in("mei-chen")
    submission_service.post(BATCH_URL, json=BATCH)
    client.post("/run/start")
    change_run(app, {"day": 1})
    answer_with_rulebook(submission_service, 1)
    advance(client, 1, "memo")
    submission_service.reset()

    return find_run(app)
