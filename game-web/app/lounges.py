"""Peer Review Lounges: open, join, guess, reveal and score a pack together."""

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

from app.clock import count_seconds_left, now
from app.login import DATABASE, login_required, players_collection
from app.packs import (
    ANSWER_LABELS,
    MAX_PACK_REQUEST_BYTES,
    MAX_PACKS_EACH,
    PACES,
    count_texts,
    find_pack,
    keep_pack_file,
    list_packs,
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
PEER_REVIEW = "Peer Review"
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

NO_SUCH_PACK = "Pack not found."
NO_SUCH_LOUNGE = "No Lounge with that code."
LOUNGE_FULL = "Lounge full."
LOUNGE_CLOSED = "Lounge closed."
LOUNGE_ALREADY_OPEN = "Close your Lounge first."

blueprint = Blueprint("lounges", __name__)


def lounges_collection():
    """Return the lounges collection of the app's database."""
    return current_app.config["MONGO_CLIENT"][DATABASE]["lounges"]


def still_open(code):
    """Every change filters on this, so a Lounge that just closed stays closed."""
    return {"code": code, "delete_after": {"$gt": now()}}


def being_guessed(code, number):
    """A change to a text's round filters on this, so a stale one does nothing."""
    return {**still_open(code), "phase": "guessing", "text_number": number}


def make_codes():
    """Make a few random codes to try, in case one is taken."""
    return [make_code() for _ in range(CODE_TRIES)]


def make_code():
    """Make one random Lounge code of digits."""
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
    """Close the host's other Lounges and open one under the first free code.

    Return the code, or stop with 503 if every code tried was taken.
    """
    lounges = lounges_collection()
    lounges.create_index("code", unique=True)
    lounges.create_index("delete_after", expireAfterSeconds=0)
    lounges.create_index("host_username")
    lounges.create_index("players.username")
    close_lounges({"host_username": host_username, "phase": {"$ne": "finished"}})
    for code in codes:
        try:
            lounges.insert_one(new_lounge(code, host_username, pack))
        except DuplicateKeyError:
            continue
        return code

    return abort(NO_FREE_CODE)


def close_lounges(which):
    """Close the open Lounges that match, by making them due for deletion now."""
    still_open_ones = {**which, "delete_after": {"$gt": now()}}
    lounges_collection().update_many(still_open_ones, {"$set": {"delete_after": now()}})


def find_lounge(code):
    """MongoDB deletes closed Lounges up to a minute late, so skip them here too."""
    return lounges_collection().find_one(still_open(code), SUMMARY)


def find_my_lounge(username):
    """The Lounge this player hosts, or else one they sit in, while it is on."""
    on = {"phase": {"$ne": "finished"}, "delete_after": {"$gt": now()}}
    lounges = lounges_collection()
    hosted = lounges.find_one({**on, "host_username": username}, SUMMARY)

    return hosted or lounges.find_one({**on, "players.username": username}, SUMMARY)


def is_hosting(username):
    """Check whether the player hosts a Lounge that is still on."""
    lounge = find_my_lounge(username)

    return lounge is not None and lounge["host_username"] == username


def describe_my_lounge(username):
    """Describe the Lounge the player is in and whether they host it, or None."""
    lounge = find_my_lounge(username)
    if lounge is None:
        return None

    return {**describe_lounge(lounge), "is_host": username == lounge["host_username"]}


def render_faculty_lounge(status=200, **messages):
    """The Peer Review page: the player's packs, and the Lounge they are in."""
    packs = list_packs(session["username"])
    my_lounge = describe_my_lounge(session["username"])
    page = render_template(
        "lounges.html",
        packs=packs,
        pack_count=len(packs),
        max_packs=MAX_PACKS_EACH,
        my_lounge=my_lounge,
        hosting=bool(my_lounge and my_lounge["is_host"]),
        **messages,
    )

    return page, status


def read_texts(code, which):
    """The Lounge may have closed since it was last read, so it may be gone."""
    wanted = {"_id": 0, "code": 1, "texts": which}
    found = lounges_collection().find_one(still_open(code), wanted)
    if found is None:
        say_lounge_closed()

    return found["texts"]


def read_text(code, number):
    """Read only the text with this number from the Lounge."""
    one_text = {"$slice": [number - 1, 1]}

    return read_texts(code, one_text)[0]["text"]


def guest_names(lounge):
    """List the usernames of the Lounge's guests, without the host."""
    return [guest["username"] for guest in lounge["players"]]


def is_member(lounge, username):
    """Check whether the player hosts the Lounge or sits in it."""
    return username == lounge["host_username"] or username in guest_names(lounge)


def find_lounge_for(code, username):
    """Return the open Lounge with this code if the player is in it, else 404."""
    return check_member(find_lounge(code), username)


def check_member(lounge, username):
    """Return the Lounge if the player is in it, else stop with Lounge closed."""
    if lounge is None or not is_member(lounge, username):
        say_lounge_closed()

    return lounge


def say_lounge_closed():
    """Stop with a 404 page that says the Lounge is closed."""
    page = render_template("error.html", message=LOUNGE_CLOSED)
    abort(make_response(page, 404))


def offer_to_join(lounge, username):
    """A link to a Lounge that is on asks a player who is not in it yet."""
    if lounge is None or lounge["phase"] == "finished" or is_member(lounge, username):
        return None

    shown = describe_lounge(lounge)

    return render_template(
        "ask.html",
        title="Join",
        place=PEER_REVIEW,
        question=f"Join Lounge {shown['code_shown']}?",
        detail=f"{shown['pack_name']}. {shown['size']}. {shown['pace']}.",
        action=url_for("lounges.join"),
        fields={"code": lounge["code"]},
        back=url_for("lounges.show_lounges"),
    )


def explain_cannot_host(pack, username):
    """Return why the player cannot open a Lounge with this pack, or None."""
    if pack is None:
        return NO_SUCH_PACK
    if is_hosting(username):
        return LOUNGE_ALREADY_OPEN

    return None


def draw_lounge(lounge, username):
    """Render the Lounge page for a member, revealing the answer if time is up."""
    lounge = reveal_when_time_is_up(check_member(lounge, username))
    keep_host_present(lounge, username)

    return render_template("lounge.html", **build_page(lounge, username))


def ask_before_going(lounge, username):
    """Ask the host before closing the Lounge, or a guest before leaving it."""
    if username == lounge["host_username"]:
        return ask_to_close(lounge)

    return ask_to_leave(lounge)


def ask_to_close(lounge):
    """The host's × ends the Lounge for everyone, so it asks first."""
    code = lounge["code"]

    return {
        "title": "Close",
        "question": f"Close Lounge {show_code(code)} for everyone?",
        "action": url_for("lounges.close", code=code),
        "back": url_for("lounges.show_lounge", code=code),
    }


def ask_to_leave(lounge):
    """A guest's × gives up their seat, so it asks first."""
    code = lounge["code"]

    return {
        "title": "Leave",
        "question": f"Leave Lounge {show_code(code)}?",
        "detail": "You lose your seat and score.",
        "action": url_for("lounges.leave", code=code),
        "back": url_for("lounges.show_lounge", code=code),
    }


def leave_lounge(lounge, username):
    """A guest who leaves no longer holds up the answer."""
    if username == lounge["host_username"]:
        abort(403)

    remove_guest(lounge["code"], username)
    reveal_once_all_guessed(lounge["code"], lounge["text_number"])


def remove_guest(code, username):
    """Take a guest's seat away while the Lounge is open and not finished."""
    seated = {**still_open(code), "phase": {"$ne": "finished"}}
    change = {"$pull": {"players": {"username": username}}, "$inc": {"version": 1}}
    lounges_collection().update_one(seated, change)


def join_lounge(code, username):
    """Seat the player in the Lounge with this code, or return the problem."""
    lounge = find_lounge(code) if CODE.fullmatch(code) else None
    if lounge is None or lounge["phase"] == "finished":
        return NO_SUCH_LOUNGE
    if username == lounge["host_username"]:
        return None

    if not add_guest(code, username):
        return explain_failed_join(code, username)

    return None


def add_guest(code, username):
    """Seat the player if the Lounge is open and has room; return whether it did."""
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
    """Keep a playing Lounge open while the host is here, at most one write a minute."""
    if username != lounge["host_username"]:
        return

    due = {"$gt": now(), "$lt": now() + HOST_AWAY_TIME - PRESENCE_WRITE_GAP}
    host_was_here = {"code": lounge["code"], "phase": {"$in": PLAYING}}
    later = {"$set": {"delete_after": now() + HOST_AWAY_TIME}}
    lounges_collection().update_one({**host_was_here, "delete_after": due}, later)


def list_answers(texts):
    """List the answer of each text, in order."""
    return [text["answer"] for text in texts]


def count_revealed(lounge):
    """Count the texts whose answers have been shown so far."""
    if lounge["phase"] == "lobby":
        return 0
    if lounge["phase"] == "guessing":
        return lounge["text_number"] - 1

    return lounge["text_number"]


def count_correct(guesses, answers):
    """Count a guest's guesses that match these answers, text by text."""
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
        return verdict, f"{ANSWER_LABELS[guess]}, {verdict}" if guess else "No pick"

    return "seated", ""


def show_face(phase, guess, username):
    """What is on the front of a guest's card: their initial, or their guess."""
    if phase == "guessing":
        return ""
    if phase == "revealed":
        return ANSWER_LABELS[guess][0] if guess else "-"

    return username[0].upper()


def build_cards(lounge, username):
    """Build a card for each guest: score so far, state, words and face."""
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


def show_code(code):
    """The code is shown in two halves, which are easier to read out."""
    return f"{code[:CODE_LENGTH // 2]} {code[CODE_LENGTH // 2:]}"


def describe_lounge(lounge):
    """Describe a Lounge for its pages: code, pack, pace, phase and texts."""
    return {
        "code": lounge["code"],
        "code_shown": show_code(lounge["code"]),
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
    """Return the seconds left and in all while a text is guessed, else nothing."""
    if lounge["phase"] != "guessing":
        return {}

    whole_time = lounge["guessing_ends_at"] - lounge["guessing_started_at"]
    seconds_left = count_seconds_left(lounge["guessing_ends_at"])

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
    """Return the text's answer once it is revealed, else nothing."""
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
        "waiting_for_guests": not cards,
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
    view = {**view, "way_out": "Close" if view["is_host"] else "Leave"}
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
    """Return the next phase and text number; the last reveal leads to finished."""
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
    """Advance the Lounge only if it is still at the step the host saw."""
    if seen_step == (lounge["phase"], lounge["text_number"]):
        advance_lounge(lounge)


def expect_step(lounge):
    """The step that was read, and for Start a guest, so one leaving cannot slip by."""
    phase, number = lounge["phase"], lounge["text_number"]
    expected = {**still_open(lounge["code"]), "phase": phase, "text_number": number}
    if phase == "lobby":
        return {**expected, "players.0": {"$exists": True}}

    return expected


def advance_lounge(lounge):
    """Filtered on the step that was read, so two clicks at once move one step."""
    phase, number = lounge["phase"], lounge["text_number"]
    new_phase, new_number = next_step(phase, number, len(lounge["texts"]))
    expected = expect_step(lounge)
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
    """Start the guessing clock for this text, timed by its length and the pace."""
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
    """Add each guest's right guesses and guesses made to their stats."""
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
    """Read the time button and text number from the form; anything else gets 400."""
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
    """Set a new end time for the text being guessed, if the filter still matches."""
    text_up = being_guessed(lounge["code"], lounge["text_number"])
    change = {"$set": {"guessing_ends_at": ends_at}, "$inc": {"version": 1}}
    lounges_collection().update_one({**text_up, **when}, change)


def read_guess(lounge, username):
    """Read a guest's pick and text number; the host gets 403, a bad form 400."""
    choice = request.form.get("guess")
    text_number = request.form.get("text_number", "")
    if username == lounge["host_username"]:
        abort(403)
    if choice not in ANSWER_LABELS or not TEXT_NUMBER.fullmatch(text_number):
        abort(400)

    return choice, int(text_number)


def page_after_guess(code, text_number):
    """htmx keeps only the view, so ask as a poll does: a moved page loads again."""
    if request.headers.get("HX-Request"):
        return url_for("lounges.show_lounge_view", code=code, page=text_number)

    return url_for("lounges.show_lounge", code=code)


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


def reveal_when_time_is_up(lounge):
    """Another request may have revealed it first, so read it again either way."""
    if (
        lounge["phase"] != "guessing"
        or count_seconds_left(lounge["guessing_ends_at"]) > 0
    ):
        return lounge

    reveal(lounge["code"], lounge["text_number"])

    return find_lounge(lounge["code"]) or lounge


def find_hosted_lounge(code):
    """Return the Lounge with this code if the player hosts it; a guest gets 403."""
    lounge = find_lounge_for(code, session["username"])
    if lounge["host_username"] != session["username"]:
        abort(403)

    return lounge


@blueprint.get("/lounges")
@login_required
def show_lounges():
    """Show the Peer Review page: the player's packs and their Lounge."""
    return render_faculty_lounge()


@blueprint.post("/lounges")
@login_required
def open_lounge():
    """Open a Lounge with the chosen pack, or show Peer Review with the problem."""
    pack = find_pack(request.form.get("pack", ""), session["username"])
    problem = explain_cannot_host(pack, session["username"])
    if problem:
        return render_faculty_lounge(400, error=problem)

    code = create_lounge(session["username"], pack, make_codes())

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/lounges/join")
@login_required
def join():
    """Join the Lounge whose code was typed, ignoring anything but digits."""
    code = re.sub("[^0-9]", "", request.form.get("code", ""))
    problem = join_lounge(code, session["username"])
    if problem:
        return render_faculty_lounge(400, join_error=problem, code=code)

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/packs/upload")
@login_required
def upload_pack():
    """Here, not in packs.py, because a refused file redraws the Peer Review page."""
    request.max_content_length = MAX_PACK_REQUEST_BYTES
    problem = keep_pack_file(request.files.get("pack"), session["username"])
    if problem:
        return render_faculty_lounge(400, upload_error=problem)

    return redirect(url_for("lounges.show_lounges"))


@blueprint.get("/lounges/<code>")
@login_required
def show_lounge(code):
    """Ask a player to join the Lounge, or show it if they are in it."""
    lounge = find_lounge(code)

    return offer_to_join(lounge, session["username"]) or draw_lounge(
        lounge, session["username"]
    )


@blueprint.get("/lounges/<code>/view")
@login_required
def show_lounge_view(code):
    """Answer a poll with what changed; a closed Lounge stops the polling."""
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
    """Move the host's Lounge on one step, if it is where their page was."""
    lounge = find_hosted_lounge(code)
    advance_from(lounge, read_seen_step())

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.post("/lounges/<code>/time")
@login_required
def give_or_take_time(code):
    """Add or take away guessing time in the host's Lounge."""
    lounge = find_hosted_lounge(code)
    change_time(lounge, *read_time_change())

    return redirect(url_for("lounges.show_lounge", code=code))


@blueprint.get("/lounges/<code>/leave")
@login_required
def ask_before_leaving(code):
    """Ask before the host closes the Lounge or a guest leaves it."""
    lounge = find_lounge_for(code, session["username"])

    question = ask_before_going(lounge, session["username"])
    return render_template("ask.html", place=PEER_REVIEW, **question)


@blueprint.post("/lounges/<code>/leave")
@login_required
def leave(code):
    """Give up the guest's seat and go back to Peer Review."""
    leave_lounge(find_lounge_for(code, session["username"]), session["username"])

    return redirect(url_for("lounges.show_lounges"))


@blueprint.post("/lounges/<code>/close")
@login_required
def close(code):
    """Close the host's Lounge for everyone and go back to Peer Review."""
    find_hosted_lounge(code)
    close_lounges({"code": code})

    return redirect(url_for("lounges.show_lounges"))


@blueprint.post("/lounges/<code>/guess")
@login_required
def make_guess(code):
    """Record a guest's pick for the text on screen, then show the Lounge."""
    lounge = find_lounge_for(code, session["username"])
    choice, text_number = read_guess(lounge, session["username"])
    record_guess(lounge, session["username"], choice, text_number)

    return redirect(page_after_guess(code, text_number))
