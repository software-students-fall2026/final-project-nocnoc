"""Accounts and sessions: sign in, register, sign out, and request checks."""

import re
import secrets
from functools import wraps

from flask import (
    Blueprint,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

DATABASE = "homework"
USERNAME_RULE = re.compile(r"[a-z0-9_-]{3,20}")
PASSWORD_LENGTHS = range(8, 129)
# Checked for an unknown username, so that answer takes as long as a wrong password.
DUMMY_HASH = generate_password_hash(secrets.token_hex(16))

WRONG_SIGN_IN = "Wrong username or password."
BAD_USERNAME = "Username: 3 to 20 letters, numbers, - or _."
BAD_PASSWORD = "Password: 8 to 128 characters."
USERNAME_TAKEN = "Username taken."
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
TRUSTED_FETCH_SITES = {"same-origin", "none"}

blueprint = Blueprint("login", __name__)


def login_required(view):
    """Wrap a page so only a signed-in player sees it; others go to the Title screen."""

    @wraps(view)
    def check_signed_in(*args, **kwargs):
        if not session_matches_a_player():
            session.clear()
            return send_to_title()

        return view(*args, **kwargs)

    return check_signed_in


def send_to_title():
    """htmx would put the Title screen inside the box it updates, so reload instead."""
    title = url_for("login.show_title")
    if request.headers.get("HX-Request") == "true":
        return "", 200, {"HX-Redirect": title}

    return redirect(title)


def session_matches_a_player():
    """Check that the session's username and token still match a stored player."""
    username = session.get("username")
    token = session.get("session_token")
    if username is None or token is None:
        return False

    match = {"username": username, "session_token": token}
    return players_collection().find_one(match, {"_id": 1}) is not None


def players_collection():
    """Return the players collection of the app's database."""
    return current_app.config["MONGO_CLIENT"][DATABASE]["players"]


def new_player():
    """Return the fields a new player starts with: no character, no stats."""
    return {
        "character": None,
        "stats": {
            "stories_finished": 0,
            "best_score": 0,
            "endings_reached": {},
            "students_saved": 0,
            "students_wrongly_referred": 0,
            "lounge_guesses": {"correct": 0, "total": 0},
        },
        "story_run": None,
    }


def read_username():
    """Read the username from the form, trimmed and in lower case."""
    return request.form.get("username", "").strip().lower()


def start_session(username, token):
    """Clear the old session and sign this browser in as the player for a week."""
    session.clear()
    session["username"] = username
    session["session_token"] = token
    session.permanent = True


def end_every_session():
    """Sign the player out on every browser by giving them a new token."""
    new_token = {"$set": {"session_token": secrets.token_urlsafe(32)}}
    players_collection().update_one({"username": session["username"]}, new_token)
    session.clear()


def sign_in_player(username, password):
    """Sign in and return True if the password is right.

    An unknown username is checked against a dummy hash, so it takes as long.
    """
    player = None
    if USERNAME_RULE.fullmatch(username):
        player = players_collection().find_one({"username": username})
    stored_hash = DUMMY_HASH if player is None else player["password_hash"]
    if not check_password_hash(stored_hash, password) or player is None:
        return False

    start_session(username, player["session_token"])

    return True


def check_new_account(username, password):
    """Return the problem with a new username or password, or None."""
    if not USERNAME_RULE.fullmatch(username):
        return BAD_USERNAME
    if len(password) not in PASSWORD_LENGTHS:
        return BAD_PASSWORD

    return None


def register_player(username, password):
    """Store and sign in a new player, or return why the account was refused."""
    problem = check_new_account(username, password)
    if problem:
        return problem

    token = secrets.token_urlsafe(32)
    hashed = generate_password_hash(password)
    account = {"username": username, "password_hash": hashed, "session_token": token}
    players_collection().create_index("username", unique=True)
    try:
        players_collection().insert_one({**account, **new_player()})
    except DuplicateKeyError:
        return USERNAME_TAKEN

    start_session(username, token)

    return None


@blueprint.get("/login")
def show_title():
    """Show the Title screen, where a player signs in."""
    return render_template("title.html")


@blueprint.post("/login")
def sign_in():
    """Sign in from the Title form, or show it again with the error and 400."""
    username = read_username()
    if not sign_in_player(username, request.form.get("password", "")):
        return (
            render_template("title.html", error=WRONG_SIGN_IN, username=username),
            400,
        )

    return redirect(url_for("players.show_home"))


@blueprint.get("/register")
def show_register():
    """Show the form for making an account."""
    return render_template("register.html")


@blueprint.post("/register")
def register():
    """Make an account from the form, or show it again with the problem and 400."""
    username = read_username()
    problem = register_player(username, request.form.get("password", ""))
    if problem:
        return render_template("register.html", error=problem, username=username), 400

    return redirect(url_for("players.show_home"))


@blueprint.post("/logout")
@login_required
def sign_out():
    """Sign the player out on every browser and go back to the Title screen."""
    end_every_session()
    return redirect(url_for("login.show_title"))


@blueprint.before_app_request
def refuse_other_websites():
    """Refuse with 403 a request from another website that would change something."""
    if request.method in SAFE_METHODS:
        return None

    own_origin = request.host_url.rstrip("/")
    fetch_site = request.headers.get("Sec-Fetch-Site", "same-origin")
    origin = request.headers.get("Origin", own_origin)
    if fetch_site not in TRUSTED_FETCH_SITES or origin != own_origin:
        abort(403)

    return None
