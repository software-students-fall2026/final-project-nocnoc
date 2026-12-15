import math
import re
import secrets
from datetime import timedelta, timezone

from flask import (
    Blueprint,
    abort,
    current_app,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from pymongo.errors import DuplicateKeyError

from app.login import DATABASE, login_required, players_collection
from app.packs import (
    ANSWER_LABELS,
    PACES,
    count_texts,
    find_pack,
    now,
    render_faculty_lounge,
)

MAX_GUESTS = 10
CODE_DIGITS = "0123456789"
CODE_LENGTH = 8
CODE_TRIES = 3
UNSTARTED_TIME = timedelta(minutes=15)
HOST_AWAY_TIME = timedelta(minutes=10)
AFTER_FINISH_TIME = timedelta(minutes=5)
# However long a text is, no one waits longer than this for the answer.
MAX_GUESSING_SECONDS = 300
# What the host's two time buttons add, or leave.
TIME_STEP = timedelta(seconds=10)
TIME_CHANGES = {"more", "less"}
# The host's polling moves delete_after at most this often, not on every poll.
PRESENCE_WRITE_GAP = timedelta(minutes=1)
RECAP_CHARACTERS = 60
# A text number never needs more digits than the most texts a pack can hold.
TEXT_NUMBER = re.compile(r"[0-9]{1,2}")
CODE = re.compile(r"[0-9]{8}")
ADVANCING_PHASES = {"lobby", "guessing", "revealed"}
PLAYING = ["guessing", "revealed"]
# What a poll reads: everything but the text bodies, which can be 1 MB in all.
SUMMARY = {
    "_id": 0,
    "code": 1,
    "host_username": 1,
    "pack_name": 1,
    "pace": 1,
    "phase": 1,
    "text_number": 1,
    "players": 1,
    "version": 1,
    "guessing_started_at": 1,
    "guessing_ends_at": 1,
    "texts.answer": 1,
}
# htmx stops polling when a response has this status, and swaps nothing on 204.
STOP_POLLING = 286
NOTHING_CHANGED = 204
NO_FREE_CODE = 503
# htmx loads the whole page again when a response carries this header.
RELOAD = {"HX-Refresh": "true"}

NO_SUCH_PACK = "That pack is gone."
NO_SUCH_LOUNGE = "No Lounge has that code."
LOUNGE_FULL = f"That Lounge is full. It has {MAX_GUESTS} guests."
LOUNGE_CLOSED = "This Lounge has closed."

blueprint = Blueprint("lounges", __name__)


def lounges_collection():
    return current_app.config["MONGO_CLIENT"][DATABASE]["lounges"]


def still_open(code):
    """Every change filters on this, so a Lounge that just closed stays closed."""
    return {"code": code, "delete_after": {"$gt": now()}}


def being_guessed(code, number):
    """A change to a text's round filters on this, so a stale one does nothing."""
    return {**still_open(code), "phase": "guessing", "text_number": number}


def make_codes():
    return [make_code() for _ in range(CODE_TRIES)]


def make_code():
    return "".join(secrets.choice(CODE_DIGITS) for _ in range(CODE_LENGTH))


def new_lounge(code, host_username, pack):
    """The texts are copied in, so the pack can be deleted while the Lounge runs."""
    return {
        "code": code,
        "host_username": host_username,
        "pack_name": pack["name"],
        "pace": pack["pace"],
        "phase": "lobby",
        "text_number": 1,
        "texts": pack["texts"],
        "players": [],
        "version": 1,
        "delete_after": now() + UNSTARTED_TIME,
    }


def create_lounge(host_username, pack, codes):
    lounges = lounges_collection()
    lounges.create_index("code", unique=True)
    lounges.create_index("delete_after", expireAfterSeconds=0)
    close_lounges({"host_username": host_username})
    for code in codes:
        try:
            lounges.insert_one(new_lounge(code, host_username, pack))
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


def read_texts(code, which):
    """The Lounge may have closed since it was last read, so it may be gone."""
    wanted = {"_id": 0, "code": 1, "texts": which}
    found = lounges_collection().find_one(still_open(code), wanted)
    if found is None:
        say_lounge_closed()

    return found["texts"]


def read_text(code, number):
    one_text = {"$slice": [number - 1, 1]}

    return read_texts(code, one_text)[0]["text"]


def guest_names(lounge):
    return [guest["username"] for guest in lounge["players"]]


def is_member(lounge, username):
    return username == lounge["host_username"] or username in guest_names(lounge)


def find_lounge_for(code, username):
    lounge = find_lounge(code)
    if lounge is None or not is_member(lounge, username):
        say_lounge_closed()

    return lounge


def say_lounge_closed():
    page = render_template("error.html", message=LOUNGE_CLOSED)
    abort(make_response(page, 404))


def join_lounge(code, username):
    lounge = find_lounge(code) if CODE.fullmatch(code) else None
    if lounge is None or lounge["phase"] == "finished":
        return NO_SUCH_LOUNGE
    if username == lounge["host_username"]:
        return None

    if not add_guest(code, username):
        return explain_failed_join(code, username)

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


def explain_failed_join(code, username):
    """Read again: a double click may have added the guest, or the Lounge closed."""
    lounge = find_lounge(code)
    if lounge is None or lounge["phase"] == "finished":
        return NO_SUCH_LOUNGE
    if username in guest_names(lounge):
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
    return [text["answer"] for text in texts]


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
        return verdict, f"{ANSWER_LABELS.get(guess, 'No guess')}, {verdict}"

    return "seated", ""


def show_face(phase, guess, username):
    """What is on the front of a guest's card: their initial, or their guess."""
    if phase == "guessing":
        return ""
    if phase == "revealed":
        return ANSWER_LABELS[guess][0] if guess else "-"

    return username[0].upper()


def build_cards(lounge, username):
    answers = list_answers(lounge["texts"])
    revealed_answers = answers[: count_revealed(lounge)]
    number = lounge["text_number"]
    cards = []
    for guest in lounge["players"]:
        guess = guest["guesses"].get(str(number))
        state, status = describe_card(lounge["phase"], guess, answers[number - 1])
        score = count_correct(guest["guesses"], revealed_answers)
        name = guest["username"]
        card = {"username": name, "score": score, "state": state, "status": status}
        face = show_face(lounge["phase"], guess, name)
        cards.append({**card, "face": face, "is_me": name == username})

    return cards


def rank_cards(cards):
    """Guests with the same score share a place: 1, 1, 3."""
    ranked = sorted(cards, key=lambda card: -card["score"])
    scores = [card["score"] for card in ranked]
    placed = []
    for card in ranked:
        place = scores.index(card["score"]) + 1
        shown = {"state": "placed", "status": f"Place {place}", "face": place}
        placed.append({**card, **shown, "place": place})

    return placed


def note_table(phase, cards):
    """One line under the cards: who the table is waiting on, or how it did."""
    if phase == "guessing":
        waiting = [card["username"] for card in cards if card["state"] == "waiting"]
        return "Waiting on: " + ", ".join(waiting)
    if phase == "revealed":
        states = [card["state"] for card in cards]
        return f"{states.count('right')} of {len(cards)} right"

    return ""


def name_page(lounge):
    """What the page shows around the part a poll redraws: which text, if any."""
    if lounge["phase"] in PLAYING:
        return str(lounge["text_number"])

    return lounge["phase"]


def describe_lounge(lounge):
    """The code is shown in two halves, which are easier to read out."""
    code = lounge["code"]

    return {
        "code": code,
        "code_shown": f"{code[:CODE_LENGTH // 2]} {code[CODE_LENGTH // 2:]}",
        "pack_name": lounge["pack_name"],
        "pace": PACES[lounge["pace"]]["label"],
        "phase": lounge["phase"],
        "version": lounge["version"],
        "page": name_page(lounge),
        "text_number": lounge["text_number"],
        "text_count": len(lounge["texts"]),
        "size": count_texts(len(lounge["texts"])),
        "is_last_text": lounge["text_number"] == len(lounge["texts"]),
        "max_guests": MAX_GUESTS,
        "answers": ANSWER_LABELS,
    }


def show_clock(lounge):
    if lounge["phase"] != "guessing":
        return {}

    whole_time = lounge["guessing_ends_at"] - lounge["guessing_started_at"]
    seconds_left = count_seconds_left(lounge)

    return {
        "seconds_left": seconds_left,
        "seconds_in_all": round(whole_time.total_seconds()),
        "clock": f"{seconds_left // 60}:{seconds_left % 60:02}",
    }


def show_my_guess(lounge, username):
    """A guest's own pick. Before the reveal, no one else sees it."""
    for guest in lounge["players"]:
        if guest["username"] == username:
            return {"my_guess": guest["guesses"].get(str(lounge["text_number"]))}

    return {}


def show_answer(lounge):
    if lounge["phase"] != "revealed":
        return {}

    return {"answer": list_answers(lounge["texts"])[lounge["text_number"] - 1]}


def build_view(lounge, username):
    """Pick what this player may see. Answers and guesses stay out until the reveal."""
    cards = build_cards(lounge, username)
    if lounge["phase"] == "finished":
        cards = rank_cards(cards)

    return {
        **describe_lounge(lounge),
        "is_host": username == lounge["host_username"],
        "cards": cards,
        "guest_count": len(cards),
        "table_note": note_table(lounge["phase"], cards),
        **show_clock(lounge),
        **show_my_guess(lounge, username),
        **show_answer(lounge),
    }


def shorten_text(text):
    """The first few words, on one line."""
    one_line = " ".join(text.split())
    if len(one_line) <= RECAP_CHARACTERS:
        return one_line

    return one_line[:RECAP_CHARACTERS].rstrip() + "..."


def build_recap(lounge, texts):
    """One line for each text: how it starts, its answer, and how many got it."""
    recap = []
    for number, text in enumerate(texts, start=1):
        guesses = [guest["guesses"].get(str(number)) for guest in lounge["players"]]
        line = {"number": number, "start": shorten_text(text["text"])}
        right_count = guesses.count(text["answer"])
        recap.append({**line, "answer": text["answer"], "right_count": right_count})

    return recap


def build_page(lounge, username):
    """Add what a poll never redraws: the text on screen, or the recap at the end."""
    view = build_view(lounge, username)
    if lounge["phase"] in PLAYING:
        return {**view, "text": read_text(lounge["code"], lounge["text_number"])}
    if lounge["phase"] == "finished":
        return {**view, "recap": build_recap(lounge, read_texts(lounge["code"], 1))}

    return view


def answer_poll(lounge, username, shown):
    """A new text, or the final scores, needs the whole page, so htmx reloads it."""
    keep_host_present(lounge, username)
    if lounge["phase"] == "finished":
        return "", STOP_POLLING, RELOAD
    if shown.get("page") != name_page(lounge):
        return "", NOTHING_CHANGED, RELOAD
    if shown.get("version") == str(lounge["version"]):
        return "", NOTHING_CHANGED

    return render_template("lounge_view.html", **build_view(lounge, username))


def next_step(phase, text_number, text_count):
    if phase == "lobby":
        return "guessing", text_number
    if phase == "guessing":
        return "revealed", text_number
    if text_number < text_count:
        return "guessing", text_number + 1

    return "finished", text_number


def read_seen_step():
    """The page says which step the host saw, so a second click on it does nothing."""
    phase = request.form.get("phase")
    text_number = request.form.get("text_number", "")
    if phase not in ADVANCING_PHASES or not TEXT_NUMBER.fullmatch(text_number):
        abort(400)

    return phase, int(text_number)


def advance_from(lounge, seen_step):
    if seen_step == (lounge["phase"], lounge["text_number"]):
        advance_lounge(lounge)


def advance_lounge(lounge):
    """Filtered on the step that was read, so two clicks at once move one step."""
    phase, number = lounge["phase"], lounge["text_number"]
    new_phase, new_number = next_step(phase, number, len(lounge["texts"]))
    expected = {**still_open(lounge["code"]), "phase": phase, "text_number": number}
    time_left = AFTER_FINISH_TIME if new_phase == "finished" else HOST_AWAY_TIME
    moved = {"phase": new_phase, "text_number": new_number}
    if new_phase == "guessing":
        moved = {**moved, **start_clock(lounge, new_number)}
    change = {"$set": {**moved, "delete_after": now() + time_left}}
    result = lounges_collection().update_one(
        expected, change | {"$inc": {"version": 1}}
    )
    if result.matched_count == 1 and new_phase == "finished":
        add_guess_stats(lounge)


def start_clock(lounge, number):
    letter_count = len(read_text(lounge["code"], number))
    seconds = count_guessing_seconds(lounge["pace"], letter_count)
    started_at = now()
    ends_at = started_at + timedelta(seconds=seconds)

    return {"guessing_started_at": started_at, "guessing_ends_at": ends_at}


def count_guessing_seconds(pace, letter_count):
    """A longer text gets a longer time, at the pace the pack's author picked."""
    reading_seconds = math.ceil(letter_count / PACES[pace]["letters_per_second"])

    return min(MAX_GUESSING_SECONDS, PACES[pace]["base_seconds"] + reading_seconds)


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


def read_time_change():
    change = request.form.get("change")
    text_number = request.form.get("text_number", "")
    if change not in TIME_CHANGES or not TEXT_NUMBER.fullmatch(text_number):
        abort(400)

    return change, int(text_number)


def change_time(lounge, change, seen_number):
    """A click counts only for the text it was made on, while that text is up."""
    if (lounge["phase"], lounge["text_number"]) != ("guessing", seen_number):
        return

    if change == "more":
        give_more_time(lounge)
    else:
        leave_little_time(lounge)


def give_more_time(lounge):
    """Filtered on the time that was read, so two clicks at once add it once."""
    seen = lounge["guessing_ends_at"]
    latest = now() + timedelta(seconds=MAX_GUESSING_SECONDS)
    later = min(seen.replace(tzinfo=timezone.utc) + TIME_STEP, latest)
    still_running = {"guessing_ends_at": {"$eq": seen, "$gt": now()}}
    move_deadline(lounge, still_running, later)


def leave_little_time(lounge):
    """Only ever makes the time shorter, so a second click changes nothing."""
    soon = now() + TIME_STEP
    has_longer = {"guessing_ends_at": {"$gt": soon}}
    move_deadline(lounge, has_longer, soon)


def move_deadline(lounge, when, ends_at):
    text_up = being_guessed(lounge["code"], lounge["text_number"])
    change = {"$set": {"guessing_ends_at": ends_at}, "$inc": {"version": 1}}
    lounges_collection().update_one({**text_up, **when}, change)


def record_guess(lounge, username, guess, number):
    """The guess is for the text the guest saw, and only while its time is running."""
    guessing_now = {
        **being_guessed(lounge["code"], number),
        "guessing_ends_at": {"$gt": now()},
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
    change = {"$set": {"phase": "revealed"}, "$inc": {"version": 1}}
    lounges_collection().update_one(being_guessed(code, number), change)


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
    return render_faculty_lounge()


@blueprint.post("/lounges")
@login_required
def open_lounge():
    pack = find_pack(request.form.get("pack", ""), session["username"])
    if pack is None:
        return render_faculty_lounge(400, error=NO_SUCH_PACK)

    code = create_lounge(session["username"], pack, make_codes())

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/lounges/join")
@login_required
def join():
    code = "".join(request.form.get("code", "").split())
    problem = join_lounge(code, session["username"])
    if problem:
        return render_faculty_lounge(400, join_error=problem, code=code)

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.get("/lounges/<code>")
@login_required
def show_lounge(code):
    lounge = reveal_when_time_is_up(find_lounge_for(code, session["username"]))
    keep_host_present(lounge, session["username"])

    return render_template("lounge.html", **build_page(lounge, session["username"]))


@blueprint.get("/lounges/<code>/view")
@login_required
def show_lounge_view(code):
    lounge = find_lounge(code)
    if lounge is None or not is_member(lounge, session["username"]):
        return (
            render_template("lounge_closed.html", message=LOUNGE_CLOSED),
            STOP_POLLING,
        )

    lounge = reveal_when_time_is_up(lounge)

    return answer_poll(lounge, session["username"], request.args)


@blueprint.post("/lounges/<code>/advance")
@login_required
def advance(code):
    lounge = find_hosted_lounge(code)
    advance_from(lounge, read_seen_step())

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/lounges/<code>/time")
@login_required
def give_or_take_time(code):
    lounge = find_hosted_lounge(code)
    change_time(lounge, *read_time_change())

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
    if choice not in ANSWER_LABELS or not TEXT_NUMBER.fullmatch(text_number):
        abort(400)

    record_guess(lounge, session["username"], choice, int(text_number))

    return redirect(url_for("lounges.show_lounge", code=code))
