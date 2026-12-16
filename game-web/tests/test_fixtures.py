"""Tests for the shared fixtures, including the inline attribute check."""

import pytest
import requests
from flask import session


def add_page(app, html):
    """Serve this HTML at /page, so a test can render it."""

    def show_page():
        return html

    app.add_url_rule("/page", view_func=show_page)


@pytest.mark.parametrize(
    "html",
    [
        '<p style="color: red">Late</p>',
        '<button class="stamp" onclick="stamp()">Graded</button>',
        "<p STYLE=color:red>Late</p>",
        '<img\n  src="dean.png"\n  onerror = "hide()">',
        '<button title="score > 80" onclick="stamp()">Graded</button>',
    ],
    ids=["style", "event", "uppercase_unquoted", "many_lines", "after_quoted_bracket"],
)
def test_page_with_inline_attribute_fails(app, client, html):
    add_page(app, html)

    with pytest.raises(AssertionError, match="Inline attribute"):
        client.get("/page")


def test_page_without_inline_attributes_passes(app, client):
    html = '<p title="my style = formal" data-state="on">Set style="x" on = 1</p>'
    add_page(app, html)

    assert client.get("/page").text == html


def test_sign_in_sets_the_player(app, client, sign_in):
    def show_player():
        return session["username"]

    app.add_url_rule("/player", view_func=show_player)
    sign_in("mei-chen")

    assert client.get("/player").text == "mei-chen"


def test_submission_service_gives_the_registered_reply(submission_service):
    url = "http://submission-service:8000/health"
    submission_service.get(url, json={"status": "ok"})

    assert requests.get(url, timeout=1).json() == {"status": "ok"}
