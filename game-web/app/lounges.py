import hashlib
import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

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
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app.login import DATABASE, login_required, players_collection

MAX_FILE_BYTES = 1024 * 1024
# The form around the file adds a little to the request, so the request may be a
# little bigger than the file. A file between the two gets our own message.
MAX_UPLOAD_REQUEST_BYTES = MAX_FILE_BYTES + 16 * 1024
MAX_TEXTS = 200
MAX_TEXT_CHARACTERS = 5000
CODE_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
CODE_LENGTH = 4
LIFETIME = timedelta(days=1)
MAX_GUESTS = 30
GUESS_LABELS = {"human": "Human", "ai": "AI"}
# A text number never needs more digits than the most texts a Lounge can hold.
TEXT_NUMBER = re.compile(r"[0-9]{1,3}")
FINGERPRINT_LENGTH = 16
ADVANCING_PHASES = {"lobby", "guessing", "revealed"}
SHOWING_A_TEXT = {"guessing", "revealed"}
# htmx stops polling when a response has this status, and swaps nothing on 204.
STOP_POLLING = 286
NOTHING_CHANGED = 204

NOT_A_JSON_FILE = "Pick a .json file to upload."
FILE_TOO_BIG = (
    f"That file is too big. Keep it under {MAX_FILE_BYTES // 1024 // 1024} MB."
)
BAD_TEXTS = (
    f"That file needs a list of 1 to {MAX_TEXTS} texts. Each one needs a text of "
    f"up to {MAX_TEXT_CHARACTERS} letters, and is_ai set to true or false."
)
NO_SUCH_LOUNGE = "There is no open Lounge with that code. Check the letters!"
LOUNGE_FULL = f"That Lounge is full. It already has {MAX_GUESTS} guests."

blueprint = Blueprint("lounges", __name__)


class UploadedText(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARACTERS)
    is_ai: bool


UPLOAD = TypeAdapter(
    Annotated[list[UploadedText], Field(min_length=1, max_length=MAX_TEXTS)]
)


def lounges_collection():
    return current_app.config["MONGO_CLIENT"][DATABASE]["lounges"]


def now():
    return datetime.now(timezone.utc)


def read_upload(upload):
    if upload is None or not upload.filename.lower().endswith(".json"):
        return None, NOT_A_JSON_FILE

    contents = upload.read()
    if len(contents) > MAX_FILE_BYTES:
        return None, FILE_TOO_BIG

    try:
        texts = UPLOAD.validate_json(contents)
    except ValidationError:
        return None, BAD_TEXTS

    return [text.model_dump() for text in texts], None


def make_code():
    return "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH))


def new_lounge(host_username, texts):
    return {
        "code": make_code(),
        "host_username": host_username,
        "phase": "lobby",
        "text_number": 1,
        "texts": texts,
        "players": [],
        "delete_after": now() + LIFETIME,
    }


def create_lounge(host_username, texts):
    lounges = lounges_collection()
    lounges.create_index("code", unique=True)
    lounges.create_index("delete_after", expireAfterSeconds=0)
    lounge = new_lounge(host_username, texts)
    lounges.insert_one(lounge)

    return lounge["code"]


def find_lounge(code):
    """MongoDB deletes expired Lounges up to a minute late, so skip them here too."""
    return lounges_collection().find_one({"code": code, "delete_after": {"$gt": now()}})


def keep_alive():
    return {"delete_after": now() + LIFETIME}


def guest_names(lounge):
    return [guest["username"] for guest in lounge["players"]]


def is_member(lounge, username):
    return username == lounge["host_username"] or username in guest_names(lounge)


def find_lounge_for(code, username):
    lounge = find_lounge(code)
    if lounge is None or not is_member(lounge, username):
        abort(404)

    return lounge


def join_lounge(code, username):
    lounge = find_lounge(code)
    if lounge is None or lounge["phase"] == "finished":
        return NO_SUCH_LOUNGE
    if username == lounge["host_username"]:
        return None

    if not add_guest(code, username):
        return already_a_guest_or_full(code, username)

    return None


def add_guest(code, username):
    has_room = {
        "code": code,
        "phase": {"$ne": "finished"},
        "players.username": {"$ne": username},
        f"players.{MAX_GUESTS - 1}": {"$exists": False},
    }
    guest = {"username": username, "guesses": {}}
    change = {"$push": {"players": guest}, "$set": keep_alive()}

    return lounges_collection().update_one(has_room, change).matched_count == 1


def already_a_guest_or_full(code, username):
    """Read again, because a double click on Join may have added the guest already."""
    lounge = find_lounge(code)
    if lounge is not None and username in guest_names(lounge):
        return None

    return LOUNGE_FULL


def count_revealed(lounge):
    if lounge["phase"] == "lobby":
        return 0
    if lounge["phase"] == "guessing":
        return lounge["text_number"] - 1

    return lounge["text_number"]


def count_correct(guesses, texts):
    correct = 0
    for number, text in enumerate(texts, start=1):
        answer = "ai" if text["is_ai"] else "human"
        if guesses.get(str(number)) == answer:
            correct += 1

    return correct


def list_scores(lounge):
    revealed_texts = lounge["texts"][: count_revealed(lounge)]
    scores = []
    for guest in lounge["players"]:
        score = count_correct(guest["guesses"], revealed_texts)
        scores.append({"username": guest["username"], "score": score})

    return sorted(scores, key=lambda score: -score["score"])


def show_current_text(lounge):
    if lounge["phase"] not in SHOWING_A_TEXT:
        return {}

    text = lounge["texts"][lounge["text_number"] - 1]
    if lounge["phase"] == "guessing":
        return {"text": text["text"]}

    answer = GUESS_LABELS["ai" if text["is_ai"] else "human"]

    return {"text": text["text"], "answer": answer}


def build_view(lounge, username):
    """Pick what this player may see. The answers stay out until the reveal."""
    number = str(lounge["text_number"])
    guesses = {guest["username"]: guest["guesses"] for guest in lounge["players"]}
    is_host = username == lounge["host_username"]
    return {
        "code": lounge["code"],
        "phase": lounge["phase"],
        "is_host": is_host,
        "text_number": lounge["text_number"],
        "text_count": len(lounge["texts"]),
        "max_guests": MAX_GUESTS,
        "my_guess": GUESS_LABELS.get(guesses.get(username, {}).get(number)),
        "guessed_count": count_guessed(guesses, number) if is_host else None,
        "scores": list_scores(lounge),
        **show_current_text(lounge),
    }


def count_guessed(guesses, number):
    """Only the host sees this, so a guest's screen does not redraw on every guess."""
    return sum(1 for guest_guesses in guesses.values() if number in guest_guesses)


def fingerprint(view):
    """Redrawing an unchanged screen would drop a click or the keyboard focus."""
    shown = json.dumps(view, sort_keys=True)

    return hashlib.sha256(shown.encode()).hexdigest()[:FINGERPRINT_LENGTH]


def next_step(phase, text_number, text_count):
    if phase == "lobby":
        return "guessing", text_number
    if phase == "guessing":
        return "revealed", text_number
    if text_number < text_count:
        return "guessing", text_number + 1

    return "finished", text_number


def read_expected_step():
    """The page says which step the host saw, so a second click on it does nothing."""
    phase = request.form.get("phase")
    text_number = request.form.get("text_number", "")
    if phase not in ADVANCING_PHASES or not TEXT_NUMBER.fullmatch(text_number):
        abort(400)

    return phase, int(text_number)


def advance_lounge(lounge, phase, text_number):
    new_phase, new_number = next_step(phase, text_number, len(lounge["texts"]))
    expected = {"code": lounge["code"], "phase": phase, "text_number": text_number}
    change = {"$set": {"phase": new_phase, "text_number": new_number, **keep_alive()}}
    result = lounges_collection().update_one(expected, change)
    if result.matched_count == 1 and new_phase == "finished":
        add_guess_stats(lounge)


def add_guess_stats(lounge):
    for guest in lounge["players"]:
        added = {
            "stats.lounge_guesses.correct": count_correct(
                guest["guesses"], lounge["texts"]
            ),
            "stats.lounge_guesses.total": len(guest["guesses"]),
        }
        players_collection().update_one(
            {"username": guest["username"]}, {"$inc": added}
        )


def record_guess(lounge, username, guess):
    number = lounge["text_number"]
    guessing_now = {
        "code": lounge["code"],
        "phase": "guessing",
        "text_number": number,
        "players.username": username,
    }
    change = {"$set": {f"players.$.guesses.{number}": guess, **keep_alive()}}
    lounges_collection().update_one(guessing_now, change)


@blueprint.get("/lounges")
@login_required
def show_lounges():
    return render_template("lounges.html")


@blueprint.post("/lounges")
@login_required
def upload_texts():
    request.max_content_length = MAX_UPLOAD_REQUEST_BYTES
    texts, problem = read_upload(request.files.get("texts"))
    if problem:
        return render_template("lounges.html", error=problem), 400

    code = create_lounge(session["username"], texts)

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/lounges/join")
@login_required
def join():
    code = request.form.get("code", "").strip().upper()
    problem = join_lounge(code, session["username"])
    if problem:
        return render_template("lounges.html", join_error=problem, code=code), 400

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.get("/lounges/<code>")
@login_required
def show_lounge(code):
    lounge = find_lounge_for(code, session["username"])
    view = build_view(lounge, session["username"])

    return render_template("lounge.html", seen=fingerprint(view), **view)


@blueprint.get("/lounges/<code>/view")
@login_required
def show_lounge_view(code):
    lounge = find_lounge(code)
    if lounge is None or not is_member(lounge, session["username"]):
        return render_template("lounge_closed.html"), STOP_POLLING

    view = build_view(lounge, session["username"])
    seen = fingerprint(view)
    if view["phase"] == "finished":
        return render_template("lounge_view.html", seen=seen, **view), STOP_POLLING
    if request.args.get("seen") == seen:
        return "", NOTHING_CHANGED

    return render_template("lounge_view.html", seen=seen, **view)


@blueprint.post("/lounges/<code>/advance")
@login_required
def advance(code):
    lounge = find_lounge_for(code, session["username"])
    if lounge["host_username"] != session["username"]:
        abort(403)

    advance_lounge(lounge, *read_expected_step())

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/lounges/<code>/guess")
@login_required
def make_guess(code):
    lounge = find_lounge_for(code, session["username"])
    choice = request.form.get("guess")
    if lounge["host_username"] == session["username"]:
        abort(403)
    if choice not in GUESS_LABELS:
        abort(400)

    record_guess(lounge, session["username"], choice)

    return redirect(url_for("lounges.show_lounge", code=code))
