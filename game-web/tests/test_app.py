"""Tests for the app factory: blueprints, settings, health, headers, favicon."""

import pytest
from flask import request

from app import create_app


def test_every_area_has_a_blueprint(app):
    assert set(app.blueprints) == {
        "login",
        "players",
        "story_run",
        "leaderboard",
        "lounges",
        "packs",
    }


def test_health_is_ok_when_mongo_answers(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_health_fails_when_mongo_is_down(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "only-for-tests")
    monkeypatch.setenv("SUBMISSION_URL", "http://submission-service:8000")
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost:1")

    response = create_app().test_client().get("/health")

    assert response.status_code == 503
    assert response.json == {"status": "database unreachable"}


@pytest.mark.parametrize("missing", ["SECRET_KEY", "SUBMISSION_URL"])
def test_missing_setting_stops_the_app(monkeypatch, missing):
    monkeypatch.setenv("SECRET_KEY", "only-for-tests")
    monkeypatch.setenv("SUBMISSION_URL", "http://submission-service:8000")
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost:1")
    monkeypatch.delenv(missing)

    with pytest.raises(KeyError, match=missing):
        create_app()


def test_app_trusts_the_proxy_scheme_but_not_its_host(app, client):
    def show_address():
        return request.url_root

    app.add_url_rule("/address", view_func=show_address)
    headers = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "homework.example"}

    assert client.get("/address", headers=headers).text == "https://localhost/"


@pytest.mark.parametrize(
    "path",
    ["/", "/health", "/static/game.css", "/favicon.ico", "/no-such-page"],
    ids=["page", "health", "static_file", "favicon", "error_page"],
)
def test_every_response_carries_the_security_headers(client, path):
    headers = client.get(path).headers

    assert headers["Strict-Transport-Security"] == "max-age=31536000"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "same-origin"
    assert headers["Content-Security-Policy"] == (
        "default-src 'self'; form-action 'self'; base-uri 'self'; "
        "frame-ancestors 'none'"
    )


def test_favicon_is_served_so_browsers_get_no_404(client):
    response = client.get("/favicon.ico")

    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"
