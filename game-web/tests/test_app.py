import pytest
from flask import request

from app import create_app


def test_every_area_has_a_blueprint(app):
    assert set(app.blueprints) == {
        "login",
        "players",
        "story_run",
        "shop",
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
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost:1")

    response = create_app().test_client().get("/health")

    assert response.status_code == 503
    assert response.json == {"status": "database unreachable"}


def test_missing_secret_key_stops_the_app(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost:1")

    with pytest.raises(KeyError, match="SECRET_KEY"):
        create_app()


def test_app_sees_the_address_the_proxy_received(app, client):
    def show_address():
        return request.url_root

    app.add_url_rule("/address", view_func=show_address)
    headers = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "homework.example"}

    assert client.get("/address", headers=headers).text == "https://homework.example/"
