"""Tests for registering, signing in and out, sessions, forms and error pages."""

import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import pytest
from pymongo import MongoClient

from app import login

PASSWORD = "correct horse battery"
STYLESHEET = Path(__file__).parent.parent / "static" / "game.css"
PUBLIC_ENDPOINTS = {
    "login.show_title",
    "login.sign_in",
    "login.show_register",
    "login.register",
    "check_health",
    "send_favicon",
    "static",
}


def register(client, username="mei-chen", password=PASSWORD):
    """Send the register form; the defaults make a valid new player."""
    return client.post("/register", data={"username": username, "password": password})


def sign_in_with_password(client, username="mei-chen", password=PASSWORD):
    """Send the sign-in form; the defaults are Mei's."""
    return client.post("/login", data={"username": username, "password": password})


def players_in_database(app):
    """Return the players collection of the test database."""
    return app.config["MONGO_CLIENT"]["homework"]["players"]


def find_player(app, username):
    """Return the stored player, without the database id."""
    return players_in_database(app).find_one({"username": username}, {"_id": 0})


def session_of(client):
    """Return a copy of what the client's session holds."""
    with client.session_transaction() as session:
        return dict(session)


def signed_in_as(app, username):
    """Return the session a signed-in player should have, with their token."""
    token = find_player(app, username)["session_token"]
    return {"username": username, "session_token": token, "_permanent": True}


def other_device(app, username):
    """Sign the player in on a second client and return that client."""
    device = app.test_client()
    sign_in_with_password(device, username=username)
    return device


def test_title_page_has_the_sign_in_form_in_a_window(client):
    page = client.get("/login").text

    assert '<section class="window" data-window="main"' in page
    assert '<span class="title-text">Sign in</span>' in page
    assert '<form class="form" method="post" action="/login" novalidate>' in page
    assert 'name="username"' in page
    assert '<input id="password" type="password" name="password"' in page
    assert '<a class="button" href="/register">Create account</a>' in page


def test_register_page_has_the_form_in_a_window(client):
    page = client.get("/register").text

    assert '<span class="title-text">Create account</span>' in page
    assert '<form class="form" method="post" action="/register" novalidate>' in page
    assert 'autocomplete="new-password"' in page


def test_register_creates_a_player_with_every_stat_at_zero(app, client):
    response = register(client)

    player = find_player(app, "mei-chen")
    password_hash = player.pop("password_hash")
    session_token = player.pop("session_token")
    assert response.headers["Location"] == "/"
    assert password_hash.startswith("scrypt:")
    assert len(session_token) >= 40
    assert player == {
        "character": None,
        "stats": {
            "best_score": 0,
            "endings_reached": {},
            "lounge_guesses": {"correct": 0, "total": 0},
            "stories_finished": 0,
            "students_saved": 0,
            "students_wrongly_referred": 0,
        },
        "story_run": None,
        "username": "mei-chen",
    }


def test_register_signs_the_player_in(app, client):
    register(client)

    assert session_of(client) == signed_in_as(app, "mei-chen")


def test_username_is_stored_lowercase(app, client):
    register(client, username="  Mei-Chen ")

    assert find_player(app, "mei-chen") is not None
    assert sign_in_with_password(client, username="MEI-CHEN").headers["Location"] == "/"


@pytest.mark.parametrize(
    "username, password",
    [("abc", "x" * 8), ("a" * 20, "x" * 128), ("mei_chen-2", "x" * 8)],
    ids=["shortest_name", "longest_both", "every_kind_of_character"],
)
def test_register_accepts_the_edges_of_the_rules(app, client, username, password):
    response = register(client, username, password)

    assert response.headers["Location"] == "/"
    assert find_player(app, username) is not None


@pytest.mark.parametrize(
    "username, password, message",
    [
        ("ab", PASSWORD, login.BAD_USERNAME),
        ("a" * 21, PASSWORD, login.BAD_USERNAME),
        ("mei chen", PASSWORD, login.BAD_USERNAME),
        ("mei-chen", "x" * 7, login.BAD_PASSWORD),
        ("mei-chen", "x" * 129, login.BAD_PASSWORD),
    ],
    ids=[
        "name_too_short",
        "name_too_long",
        "name_with_space",
        "password_too_short",
        "password_too_long",
    ],
)
def test_register_refuses_a_broken_rule(app, client, username, password, message):
    response = register(client, username, password)

    assert response.status_code == 400
    assert message in response.text
    assert players_in_database(app).count_documents({}) == 0
    assert "username" not in session_of(client)


def test_register_refuses_a_taken_username(app, client):
    register(client)
    client.post("/logout")
    first_hash = find_player(app, "mei-chen")["password_hash"]

    response = register(client, username="Mei-Chen", password="someone else's")

    assert response.status_code == 400
    assert login.USERNAME_TAKEN in response.text
    assert players_in_database(app).count_documents({}) == 1
    assert find_player(app, "mei-chen")["password_hash"] == first_hash
    assert "username" not in session_of(client)


def test_username_has_a_unique_index(app, client):
    register(client)

    indexes = players_in_database(app).index_information().values()

    assert {"key": [("username", 1)], "unique": True} in [
        {"key": index["key"], "unique": index.get("unique")} for index in indexes
    ]


def test_sign_in_with_the_right_password(app, client):
    register(client)
    client.post("/logout")

    response = sign_in_with_password(client)

    assert response.headers["Location"] == "/"
    assert session_of(client) == signed_in_as(app, "mei-chen")


def test_wrong_password_and_unknown_username_get_the_same_answer(client):
    register(client)
    client.post("/logout")

    wrong_password = sign_in_with_password(client, password="not the password")
    unknown_name = sign_in_with_password(client, username="nobody-here")

    assert wrong_password.status_code == unknown_name.status_code == 400
    assert login.WRONG_SIGN_IN in wrong_password.text
    assert login.WRONG_SIGN_IN in unknown_name.text
    assert "username" not in session_of(client)


def test_unknown_username_still_checks_a_hash_as_costly_as_a_real_one(
    app, client, monkeypatch
):
    register(client)
    real_hash = find_player(app, "mei-chen")["password_hash"]
    checked = []

    def remember_check(stored_hash, _password):
        checked.append(stored_hash)
        return False

    monkeypatch.setattr(login, "check_password_hash", remember_check)

    sign_in_with_password(client, username="nobody-here")

    assert checked == [login.DUMMY_HASH]
    assert login.DUMMY_HASH.split("$")[0] == real_hash.split("$")[0]


def test_signing_in_changes_nothing_in_the_player(app, client):
    register(client)
    played = {"character": {"name": "Professor Chen"}, "stats.best_score": 240}
    players_in_database(app).update_one({"username": "mei-chen"}, {"$set": played})
    client.post("/logout")
    before = find_player(app, "mei-chen")

    sign_in_with_password(client)

    assert find_player(app, "mei-chen") == before


def test_session_holds_only_the_username_and_token(app, client):
    register(client)
    client.post("/logout")
    with client.session_transaction() as session:
        session["left_over"] = "from before"

    sign_in_with_password(client)

    assert session_of(client) == signed_in_as(app, "mei-chen")


def test_session_cookie_is_locked_down_and_lasts_7_days(client):
    response = register(client)

    cookie = response.headers["Set-Cookie"]
    expires = parsedate_to_datetime(cookie.split("Expires=")[1].split(";")[0])
    days_left = (expires - datetime.now(timezone.utc)) / timedelta(days=1)

    assert cookie.startswith("__Host-session=")
    assert "Secure" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Domain=" not in cookie
    assert "Path=/;" in cookie
    assert 6.99 < days_left <= 7


def test_no_page_shows_the_password_hash_or_token(app, client):
    register(client)
    player = find_player(app, "mei-chen")

    page = client.get("/").text

    assert PASSWORD not in page
    assert player["password_hash"] not in page
    assert player["session_token"] not in page


def test_every_route_but_the_public_ones_needs_sign_in(app, client):
    urls = app.url_map.bind("localhost")
    checked = []

    for rule in app.url_map.iter_rules():
        if rule.endpoint in PUBLIC_ENDPOINTS:
            continue
        method = sorted(rule.methods - {"HEAD", "OPTIONS"})[0]
        path = urls.build(rule.endpoint, dict.fromkeys(rule.arguments, "1"), method)
        response = client.open(path, method=method)
        assert response.headers.get("Location") == "/login", f"{method} {path}"
        checked.append(path)

    assert {"/", "/logout"} <= set(checked)


def test_signed_out_htmx_request_reloads_the_whole_page_to_sign_in(client):
    response = client.get("/lounges/ABCD/view", headers={"HX-Request": "true"})

    assert response.status_code == 200
    assert response.headers["HX-Redirect"] == "/login"
    assert response.text == ""


def test_signed_in_player_sees_their_name_in_a_window(client):
    register(client)

    page = client.get("/").text

    assert '<section class="window" data-window="main"' in page
    assert "<li>mei-chen</li>" in page
    assert '<form method="post" action="/logout">' in page


@pytest.mark.parametrize(
    "username, token",
    [
        ("nobody", "token-for-kai-lee"),
        ("kai-lee", "forged"),
        ("mei-chen", "token-for-kai-lee"),
    ],
    ids=["no_player", "wrong_token", "other_players_token"],
)
def test_session_that_matches_no_player_is_signed_out(client, sign_in, username, token):
    sign_in("mei-chen")
    sign_in("kai-lee")
    with client.session_transaction() as session:
        session["username"] = username
        session["session_token"] = token

    response = client.get("/")

    assert response.headers["Location"] == "/login"
    assert not session_of(client)


def test_sign_out_ends_the_session_on_every_device(app, client):
    register(client)
    phone = other_device(app, "mei-chen")

    client.post("/logout")

    assert phone.get("/").headers["Location"] == "/login"


def test_old_cookie_cannot_open_a_new_account_with_the_same_name(app, client):
    register(client)
    players_in_database(app).delete_many({})

    register(app.test_client(), password="a different password")

    assert client.get("/").headers["Location"] == "/login"


def test_signing_in_again_keeps_other_devices_signed_in(app, client):
    register(client)

    other_device(app, "mei-chen")

    assert client.get("/").status_code == 200


def test_sign_out_ends_the_session(client):
    register(client)

    response = client.post("/logout")

    assert response.headers["Location"] == "/login"
    assert client.get("/").headers["Location"] == "/login"


@pytest.mark.parametrize(
    "path, data, message",
    [
        ("/register", {}, login.BAD_USERNAME),
        ("/login", {}, login.WRONG_SIGN_IN),
    ],
    ids=[
        "register_nothing",
        "sign_in_nothing",
    ],
)
def test_missing_fields_get_a_message_not_a_crash(client, path, data, message):
    response = client.post(path, data=data)

    assert response.status_code == 400
    assert message in response.text


def test_password_is_kept_exactly_as_typed(client):
    register(client, password="  spaced out  ")
    client.post("/logout")

    trimmed = sign_in_with_password(client, password="spaced out")
    exact = sign_in_with_password(client, password="  spaced out  ")

    assert trimmed.status_code == 400
    assert exact.headers["Location"] == "/"


def test_error_pages_keep_the_username_but_never_the_password(client):
    register(client)
    client.post("/logout")

    refused = register(client, username="kai-lee", password="tiny-pw").text
    wrong = sign_in_with_password(client, password="not-my-password").text

    assert 'value="kai-lee"' in refused
    assert "tiny-pw" not in refused
    assert 'value="mei-chen"' in wrong
    assert "not-my-password" not in wrong


@pytest.mark.parametrize(
    "path, data",
    [("/login", {"username": "nobody-here"}), ("/register", {"username": "ab"})],
    ids=["sign_in", "register"],
)
def test_errors_show_in_a_message_box_in_the_window(client, path, data):
    page = client.post(path, data={**data, "password": PASSWORD}).text

    assert '<section class="window" data-window="main"' in page
    assert re.search(r'<div class="message-box" role="alert">[^<]+</div>', page)


def test_text_fields_are_sunken_with_square_corners():
    css = STYLESHEET.read_text()

    input_rule = re.search(
        r'\ninput\[type="text"\],\ninput\[type="password"\] \{([^}]*)\}', css
    ).group(1)

    assert "box-shadow: var(--sunken);" in input_rule
    assert "border-radius: 0;" in input_rule
    assert "border: none;" in input_rule


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
    ],
    ids=["cross_site", "same_site", "other_origin", "hidden_origin"],
)
def test_other_websites_cannot_send_our_forms(app, client, headers):
    data = {"username": "mei-chen", "password": PASSWORD}

    response = client.post("/register", data=data, headers=headers)

    assert response.status_code == 403
    assert players_in_database(app).count_documents({}) == 0
    assert not session_of(client)


def test_our_own_pages_can_send_our_forms(client):
    headers = {"Sec-Fetch-Site": "same-origin", "Origin": "http://localhost"}
    data = {"username": "mei-chen", "password": PASSWORD}

    response = client.post("/register", data=data, headers=headers)

    assert response.headers["Location"] == "/"


def test_every_post_refuses_other_websites(app, client, sign_in):
    sign_in("mei-chen")
    urls = app.url_map.bind("localhost")
    posts = [rule for rule in app.url_map.iter_rules() if "POST" in rule.methods]

    for rule in posts:
        path = urls.build(rule.endpoint, dict.fromkeys(rule.arguments, "1"), "POST")
        response = client.post(path, headers={"Sec-Fetch-Site": "cross-site"})
        assert response.status_code == 403, path

    assert {"/login", "/register", "/logout"} <= {rule.rule for rule in posts}
    assert client.get("/").status_code == 200


@pytest.mark.parametrize(
    "visit, status",
    [
        (
            {
                "method": "POST",
                "path": "/login",
                "headers": {"Sec-Fetch-Site": "cross-site"},
            },
            403,
        ),
        ({"method": "GET", "path": "/no-such-page"}, 404),
        ({"method": "GET", "path": "/logout"}, 405),
        ({"method": "POST", "path": "/login", "data": {"password": "x" * 20_000}}, 413),
    ],
    ids=["other_website", "missing_page", "wrong_method", "too_big"],
)
def test_error_pages_are_plain_words_in_the_game_window(client, sign_in, visit, status):
    sign_in("mei-chen")

    response = client.open(**visit)

    assert response.status_code == status
    assert '<span class="title-text">Error</span>' in response.text
    assert re.search(
        r'<div class="message-box" role="alert">[^<]+</div>', response.text
    )


def test_a_crash_shows_plain_words_in_the_game_window(app, client, sign_in):
    sign_in("mei-chen")
    app.config["PROPAGATE_EXCEPTIONS"] = False
    app.config["MONGO_CLIENT"] = MongoClient(
        "mongodb://localhost:9", serverSelectionTimeoutMS=50
    )

    response = client.get("/")

    assert response.status_code == 500
    assert '<span class="title-text">Error</span>' in response.text
    assert "Something went wrong." in response.text
