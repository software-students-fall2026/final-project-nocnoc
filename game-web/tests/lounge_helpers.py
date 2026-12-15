import io
import json
import re
from datetime import datetime, timedelta, timezone

TEXTS = [
    {"text": "Normalization reduces redundancy.", "is_ai": False},
    {"text": "Certainly, here is my reflection.", "is_ai": True},
]
CODE_IN_URL = re.compile(r"/lounges/([0-9]{8})$")
VERSION_IN_PAGE = re.compile(r'"version": "([0-9]+)"')
TEXT_SHOWN = re.compile(r'name="text_number" value="([0-9]+)"')


def utc_now():
    """MongoDB gives back times in UTC with no time zone attached."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def lounges_in_database(app):
    return app.config["MONGO_CLIENT"]["homework"]["lounges"]


def stored_lounge(app, code):
    return lounges_in_database(app).find_one({"code": code}, {"_id": 0})


def time_left(app, code):
    return stored_lounge(app, code)["delete_after"] - utc_now()


def set_lounge(app, code, **fields):
    lounges_in_database(app).update_one({"code": code}, {"$set": fields})


def expire(app, code):
    """mongomock hides documents past a TTL index's time, as MongoDB may not yet."""
    lounges = lounges_in_database(app)
    lounges.drop_index("delete_after_1")
    set_lounge(app, code, delete_after=utc_now() - timedelta(seconds=1))


def upload(client, contents, filename="texts.json"):
    if not isinstance(contents, bytes):
        contents = json.dumps(contents).encode()
    data = {"texts": (io.BytesIO(contents), filename)}

    return client.post("/lounges", data=data, content_type="multipart/form-data")


def open_lounge(client, texts=None):
    response = upload(client, texts or TEXTS)

    return CODE_IN_URL.search(response.headers["Location"]).group(1)


def lounge_guesses(app, username):
    players = app.config["MONGO_CLIENT"]["homework"]["players"]
    return players.find_one({"username": username})["stats"]["lounge_guesses"]


def join(client, code):
    return client.post("/lounges/join", data={"code": code})


def advance(client, code, phase, text_number):
    step = {"phase": phase, "text_number": text_number}
    return client.post(f"/lounges/{code}/advance", data=step)


def guess(client, code, choice, text_number=None):
    if text_number is None:
        text_number = TEXT_SHOWN.search(client.get(f"/lounges/{code}").text).group(1)
    data = {"guess": choice, "text_number": text_number}
    return client.post(f"/lounges/{code}/guess", data=data)


def add_guests(app, code, count):
    guests = [{"username": f"guest-{i}", "guesses": {}} for i in range(count)]
    set_lounge(app, code, players=guests)


def guest_names_in(app, code):
    return [guest["username"] for guest in stored_lounge(app, code)["players"]]


def card(name, score, status):
    return (
        f'<span class="card-name">{name}</span> <span class="card-score">{score}'
        f'</span> <span class="card-status">{status}</span>'
    )


def version_on(page):
    return VERSION_IN_PAGE.search(page).group(1)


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
