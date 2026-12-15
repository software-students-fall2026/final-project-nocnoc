import math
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
from pymongo.errors import DuplicateKeyError

from app.login import DATABASE, login_required, players_collection

MAX_FILE_BYTES = 1024 * 1024
# The form around the file adds a little to the request, so the request may be a
# little bigger than the file. A file between the two gets our own message.
MAX_UPLOAD_REQUEST_BYTES = MAX_FILE_BYTES + 16 * 1024
MAX_TEXTS = 200
MAX_TEXT_CHARACTERS = 5000
MAX_GUESTS = 10
CODE_DIGITS = "0123456789"
CODE_LENGTH = 8
CODE_TRIES = 3
UNSTARTED_TIME = timedelta(minutes=15)
HOST_AWAY_TIME = timedelta(minutes=10)
AFTER_FINISH_TIME = timedelta(minutes=5)
GUESSING_TIME = timedelta(seconds=30)
# The host's polling moves delete_after at most this often, not on every poll.
PRESENCE_WRITE_GAP = timedelta(minutes=1)
GUESS_LABELS = {"human": "Human", "ai": "AI"}
# A text number never needs more digits than the most texts a Lounge can hold.
TEXT_NUMBER = re.compile(r"[0-9]{1,3}")
CODE = re.compile(r"[0-9]{8}")
ADVANCING_PHASES = {"lobby", "guessing", "revealed"}
PLAYING = ["guessing", "revealed"]
# What a poll reads: everything but the text bodies, which can be 1 MB in all.
SUMMARY = {
    "_id": 0,
    "code": 1,
    "host_username": 1,
    "phase": 1,
    "text_number": 1,
    "players": 1,
    "version": 1,
    "guessing_ends_at": 1,
    "texts.is_ai": 1,
}
# htmx stops polling when a response has this status, and swaps nothing on 204.
STOP_POLLING = 286
NOTHING_CHANGED = 204
NO_FREE_CODE = 503

NOT_A_JSON_FILE = "Pick a .json file to upload."
FILE_TOO_BIG = (
    f"That file is too big. Keep it under {MAX_FILE_BYTES // 1024 // 1024} MB."
)
BAD_TEXTS = (
    f"That file needs a list of 1 to {MAX_TEXTS} texts. Each one needs a text of "
    f"up to {MAX_TEXT_CHARACTERS} letters, and is_ai set to true or false."
)
NO_SUCH_LOUNGE = "There is no open Lounge with that code. Check the numbers!"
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


def still_open(code):
    """Every change filters on this, so a Lounge that just closed stays closed."""
    return {"code": code, "delete_after": {"$gt": now()}}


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


def make_codes():
    return [make_code() for _ in range(CODE_TRIES)]


def make_code():
    return "".join(secrets.choice(CODE_DIGITS) for _ in range(CODE_LENGTH))


def new_lounge(code, host_username, texts):
    return {
        "code": code,
        "host_username": host_username,
        "phase": "lobby",
        "text_number": 1,
        "texts": texts,
        "players": [],
        "version": 1,
        "delete_after": now() + UNSTARTED_TIME,
    }


def create_lounge(host_username, texts, codes):
    lounges = lounges_collection()
    lounges.create_index("code", unique=True)
    lounges.create_index("delete_after", expireAfterSeconds=0)
    close_lounges({"host_username": host_username})
    for code in codes:
        try:
            lounges.insert_one(new_lounge(code, host_username, texts))
        except DuplicateKeyError:
            continue
        return code

    return abort(NO_FREE_CODE)


def close_lounges(which):
    still_open_ones = {**which, "delete_after": {"$gt": now()}}
    lounges_collection().update_many(still_open_ones, {"$set": {"delete_after": now()}})


def find_lounge(code):
    """MongoDB deletes closed Lounges up to a minute late, so skip them here too."""
    return lounges_collection().find_one(still_open(code), SUMMARY)


def read_current_text(lounge):
    if lounge["phase"] not in PLAYING:
        return None

    one_text = {"_id": 0, "texts": {"$slice": [lounge["text_number"] - 1, 1]}}
    found = lounges_collection().find_one({"code": lounge["code"]}, one_text)

    return found["texts"][0]["text"]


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
    lounge = find_lounge(code) if CODE.fullmatch(code) else None
    if lounge is None or lounge["phase"] == "finished":
        return NO_SUCH_LOUNGE
    if username == lounge["host_username"]:
        return None

    if not add_guest(code, username):
        return already_a_guest_or_full(code, username)

    return None


def add_guest(code, username):
    has_room = {
        **still_open(code),
        "phase": {"$ne": "finished"},
        "players.username": {"$ne": username},
        f"players.{MAX_GUESTS - 1}": {"$exists": False},
    }
    guest = {"username": username, "guesses": {}}
    change = {"$push": {"players": guest}, "$inc": {"version": 1}}

    return lounges_collection().update_one(has_room, change).matched_count == 1


def already_a_guest_or_full(code, username):
    """Read again, because a double click on Join may have added the guest already."""
    lounge = find_lounge(code)
    if lounge is not None and username in guest_names(lounge):
        return None

    return LOUNGE_FULL


def keep_host_present(lounge, username):
    if username != lounge["host_username"]:
        return

    due = {"$gt": now(), "$lt": now() + HOST_AWAY_TIME - PRESENCE_WRITE_GAP}
    host_was_here = {"code": lounge["code"], "phase": {"$in": PLAYING}}
    later = {"$set": {"delete_after": now() + HOST_AWAY_TIME}}
    lounges_collection().update_one({**host_was_here, "delete_after": due}, later)


def list_answers(texts):
    return ["ai" if text["is_ai"] else "human" for text in texts]


def count_revealed(lounge):
    if lounge["phase"] == "lobby":
        return 0
    if lounge["phase"] == "guessing":
        return lounge["text_number"] - 1

    return lounge["text_number"]


def count_correct(guesses, answers):
    correct = 0
    for number, answer in enumerate(answers, start=1):
        if guesses.get(str(number)) == answer:
            correct += 1

    return correct


def describe_card(phase, guess, answer):
    """The state styles the card, and the status is the words on it."""
    if phase == "guessing":
        return ("guessed", "Guessed") if guess else ("waiting", "Waiting")
    if phase == "revealed":
        verdict = "right" if guess == answer else "wrong"
        return verdict, f"{GUESS_LABELS.get(guess, 'No guess')}, {verdict}"

    return "seated", ""


def build_cards(lounge):
    answers = list_answers(lounge["texts"])
    revealed_answers = answers[: count_revealed(lounge)]
    number = lounge["text_number"]
    cards = []
    for guest in lounge["players"]:
        guess = guest["guesses"].get(str(number))
        state, status = describe_card(lounge["phase"], guess, answers[number - 1])
        score = count_correct(guest["guesses"], revealed_answers)
        name = guest["username"]
        cards.append(
            {"username": name, "score": score, "state": state, "status": status}
        )

    return cards


def rank_cards(cards):
    """Guests with the same score share a place: 1, 1, 3."""
    ranked = sorted(cards, key=lambda card: -card["score"])
    scores = [card["score"] for card in ranked]
    places = [scores.index(card["score"]) + 1 for card in ranked]

    return [
        {**card, "state": "placed", "status": f"Place {place}"}
        for card, place in zip(ranked, places)
    ]


def show_current_text(lounge, text):
    if lounge["phase"] not in PLAYING:
        return {}
    if lounge["phase"] == "guessing":
        return {"text": text}

    answer = list_answers(lounge["texts"])[lounge["text_number"] - 1]

    return {"text": text, "answer": GUESS_LABELS[answer]}


def build_view(lounge, username, text):
    """Pick what this player may see. Answers and guesses stay out until the reveal."""
    guesses = {guest["username"]: guest["guesses"] for guest in lounge["players"]}
    my_guess = guesses.get(username, {}).get(str(lounge["text_number"]))
    cards = build_cards(lounge)
    return {
        "code": lounge["code"],
        "phase": lounge["phase"],
        "version": lounge["version"],
        "is_host": username == lounge["host_username"],
        "text_number": lounge["text_number"],
        "text_count": len(lounge["texts"]),
        "max_guests": MAX_GUESTS,
        "my_guess": GUESS_LABELS.get(my_guess),
        "cards": rank_cards(cards) if lounge["phase"] == "finished" else cards,
        "seconds_left": (
            count_seconds_left(lounge) if lounge["phase"] == "guessing" else None
        ),
        **show_current_text(lounge, text),
    }


def render_view(lounge, username, template):
    view = build_view(lounge, username, read_current_text(lounge))

    return render_template(template, **view)


def answer_poll(lounge, username, seen_version):
    keep_host_present(lounge, username)
    if lounge["phase"] == "finished":
        return render_view(lounge, username, "lounge_view.html"), STOP_POLLING
    if seen_version == str(lounge["version"]):
        return "", NOTHING_CHANGED

    return render_view(lounge, username, "lounge_view.html")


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
    expected = {
        **still_open(lounge["code"]),
        "phase": phase,
        "text_number": text_number,
    }
    time_left = AFTER_FINISH_TIME if new_phase == "finished" else HOST_AWAY_TIME
    moved = {"phase": new_phase, "text_number": new_number}
    if new_phase == "guessing":
        moved["guessing_ends_at"] = now() + GUESSING_TIME
    change = {"$set": {**moved, "delete_after": now() + time_left}}
    result = lounges_collection().update_one(
        expected, change | {"$inc": {"version": 1}}
    )
    if result.matched_count == 1 and new_phase == "finished":
        add_guess_stats(lounge)


def add_guess_stats(lounge):
    answers = list_answers(lounge["texts"])
    for guest in lounge["players"]:
        added = {
            "stats.lounge_guesses.correct": count_correct(guest["guesses"], answers),
            "stats.lounge_guesses.total": len(guest["guesses"]),
        }
        players_collection().update_one(
            {"username": guest["username"]}, {"$inc": added}
        )


def record_guess(lounge, username, guess, number):
    """The guess is for the text the guest saw, which may no longer be on screen."""
    guessing_now = {
        **still_open(lounge["code"]),
        "phase": "guessing",
        "text_number": number,
        "players.username": username,
    }
    change = {"$set": {f"players.$.guesses.{number}": guess}, "$inc": {"version": 1}}
    if lounges_collection().update_one(guessing_now, change).matched_count == 1:
        reveal_once_all_guessed(lounge["code"], number)


def reveal_once_all_guessed(code, number):
    """Read again after this guess, so the last of two guesses at once sees both."""
    lounge = find_lounge(code)
    if lounge is not None and all(
        str(number) in guest["guesses"] for guest in lounge["players"]
    ):
        reveal(code, number)


def reveal(code, number):
    """Filtered on the text being guessed, so a second reveal changes nothing."""
    guessing = {**still_open(code), "phase": "guessing", "text_number": number}
    change = {"$set": {"phase": "revealed"}, "$inc": {"version": 1}}
    lounges_collection().update_one(guessing, change)


def count_seconds_left(lounge):
    """MongoDB gives back a UTC time with no time zone attached."""
    ends_at = lounge["guessing_ends_at"].replace(tzinfo=timezone.utc)

    return max(0, math.ceil((ends_at - now()).total_seconds()))


def reveal_when_time_is_up(lounge):
    """Another request may have revealed it first, so read it again either way."""
    if lounge["phase"] != "guessing" or count_seconds_left(lounge) > 0:
        return lounge

    reveal(lounge["code"], lounge["text_number"])

    return find_lounge(lounge["code"]) or lounge


def find_hosted_lounge(code):
    lounge = find_lounge_for(code, session["username"])
    if lounge["host_username"] != session["username"]:
        abort(403)

    return lounge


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

    code = create_lounge(session["username"], texts, make_codes())

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/lounges/join")
@login_required
def join():
    code = "".join(request.form.get("code", "").split())
    problem = join_lounge(code, session["username"])
    if problem:
        return render_template("lounges.html", join_error=problem, code=code), 400

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.get("/lounges/<code>")
@login_required
def show_lounge(code):
    lounge = reveal_when_time_is_up(find_lounge_for(code, session["username"]))
    keep_host_present(lounge, session["username"])

    return render_view(lounge, session["username"], "lounge.html")


@blueprint.get("/lounges/<code>/view")
@login_required
def show_lounge_view(code):
    lounge = find_lounge(code)
    if lounge is None or not is_member(lounge, session["username"]):
        return render_template("lounge_closed.html"), STOP_POLLING

    lounge = reveal_when_time_is_up(lounge)

    return answer_poll(lounge, session["username"], request.args.get("version"))


@blueprint.post("/lounges/<code>/advance")
@login_required
def advance(code):
    lounge = find_hosted_lounge(code)
    advance_lounge(lounge, *read_expected_step())

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/lounges/<code>/close")
@login_required
def close(code):
    find_hosted_lounge(code)
    close_lounges({"code": code})

    return redirect(url_for("lounges.show_lounges"))


@blueprint.post("/lounges/<code>/guess")
@login_required
def make_guess(code):
    lounge = find_lounge_for(code, session["username"])
    choice = request.form.get("guess")
    text_number = request.form.get("text_number", "")
    if lounge["host_username"] == session["username"]:
        abort(403)
    if choice not in GUESS_LABELS or not TEXT_NUMBER.fullmatch(text_number):
        abort(400)

    record_guess(lounge, session["username"], choice, int(text_number))

    return redirect(url_for("lounges.show_lounge", code=code))
