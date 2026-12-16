"""Helpers for lounge and pack tests: packs, lounges, guesses and screens."""

import io
import json
import re
from datetime import datetime, timedelta, timezone

TEXTS = [
    {"text": "Normalization reduces redundancy.", "answer": "human"},
    {"text": "Certainly, here is my reflection.", "answer": "ai"},
]
PACK = {"name": "Database essays", "pace": "normal", "texts": TEXTS}
CODE_IN_URL = re.compile(r"/lounges/([0-9]{8})$")
VERSION_IN_PAGE = re.compile(r'"version": "([0-9]+)"')
PAGE_IN_PAGE = re.compile(r'"page": "([a-z0-9]+)"')
TEXT_SHOWN = re.compile(r'name="text_number" value="([0-9]+)"')
PACK_ID_ON_PAGE = re.compile(r'name="pack" value="([0-9a-f]{24})"')


def utc_now():
    """MongoDB gives back times in UTC with no time zone attached."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def lounges_in_database(app):
    """Return the lounges collection of the test database."""
    return app.config["MONGO_CLIENT"]["homework"]["lounges"]


def stored_lounge(app, code):
    """Return the lounge with this code, without the database id."""
    return lounges_in_database(app).find_one({"code": code}, {"_id": 0})


def time_left(app, code):
    """Return how long the lounge has before it is deleted."""
    return stored_lounge(app, code)["delete_after"] - utc_now()


def set_lounge(app, code, **fields):
    """Set fields of a lounge straight in the database."""
    lounges_in_database(app).update_one({"code": code}, {"$set": fields})


def expire(app, code):
    """mongomock hides documents past a TTL index's time, as MongoDB may not yet."""
    lounges = lounges_in_database(app)
    lounges.drop_index("delete_after_1")
    set_lounge(app, code, delete_after=utc_now() - timedelta(seconds=1))


def packs_in_database(app):
    """Return the packs collection of the test database."""
    return app.config["MONGO_CLIENT"]["homework"]["packs"]


def upload(client, contents, filename="pack.json"):
    """Upload a pack file, writing anything but bytes as JSON first."""
    if not isinstance(contents, bytes):
        contents = json.dumps(contents, ensure_ascii=False).encode()
    data = {"pack": (io.BytesIO(contents), filename)}

    return client.post("/packs/upload", data=data, content_type="multipart/form-data")


def make_pack(texts=None, **fields):
    """Build a pack from the default one, with these texts and fields."""
    return {**PACK, "texts": texts or TEXTS, **fields}


def save_pack(client, pack=None):
    """Upload a pack, and read its id off the faculty lounge, where it is newest."""
    response = upload(client, pack or PACK)
    assert response.status_code == 302, response.text

    return PACK_ID_ON_PAGE.search(client.get("/lounges").text).group(1)


def open_lounge_with(client, pack_id):
    """Open a lounge from a saved pack and return its code."""
    response = client.post("/lounges", data={"pack": pack_id})

    return CODE_IN_URL.search(response.headers["Location"]).group(1)


def open_lounge(client, texts=None, **fields):
    """Save a pack from these texts and fields, open a lounge, return its code."""
    return open_lounge_with(client, save_pack(client, make_pack(texts, **fields)))


def lounge_guesses(app, username):
    """Return a player's lounge guess counts: how many were right, and in all."""
    players = app.config["MONGO_CLIENT"]["homework"]["players"]
    return players.find_one({"username": username})["stats"]["lounge_guesses"]


def join(client, code):
    """Ask to join the lounge with this code."""
    return client.post("/lounges/join", data={"code": code})


def advance(client, code, phase, text_number):
    """Press the host's next button, saying the phase and text on screen."""
    step = {"phase": phase, "text_number": text_number}
    return client.post(f"/lounges/{code}/advance", data=step)


def guess(client, code, choice, text_number=None):
    """Guess for the given text, or for the one now on the client's screen."""
    if text_number is None:
        text_number = TEXT_SHOWN.search(client.get(f"/lounges/{code}").text).group(1)
    data = {"guess": choice, "text_number": text_number}
    return client.post(f"/lounges/{code}/guess", data=data)


def add_guests(app, code, count):
    """Seat this many made-up guests in the lounge, in place of any there."""
    guests = [{"username": f"guest-{i}", "guesses": {}} for i in range(count)]
    set_lounge(app, code, players=guests)


def guest_names_in(app, code):
    """List the usernames of the lounge's guests."""
    return [guest["username"] for guest in stored_lounge(app, code)["players"]]


def card(name, score, status):
    """Build the markup of a player's card as the lounge page shows it."""
    return (
        f'<span class="card-name">{name}</span> <span class="card-score">{score}'
        f'</span> <span class="card-status">{status}</span>'
    )


def version_on(page):
    """Read the lounge version a page sends with each poll."""
    return VERSION_IN_PAGE.search(page).group(1)


def shown_on(page):
    """What a screen sends with each poll: the version and the page it shows."""
    return {"version": version_on(page), "page": PAGE_IN_PAGE.search(page).group(1)}


def play_both_texts(client, sign_in, code):
    """Kai gets both right. Lena gets the first wrong and sits out the second."""
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    guess(client, code, "human")
    sign_in("lena-park")
    guess(client, code, "ai")
    sign_in("mei-chen")
    advance(client, code, "guessing", 1)
    advance(client, code, "revealed", 1)
    sign_in("kai-lee")
    guess(client, code, "ai")
    sign_in("mei-chen")
    advance(client, code, "guessing", 2)
