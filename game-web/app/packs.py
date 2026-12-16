"""Text packs for Peer Review: write, upload, list, download and delete them."""

import codecs
import io
import json
import re
from datetime import timedelta, timezone
from typing import Annotated, Literal

from bson import ObjectId
from bson.errors import InvalidId
from flask import (
    Blueprint,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
)
from pymongo.errors import DuplicateKeyError

from app.clock import now
from app.login import DATABASE, login_required

MAX_TEXTS = 60
MAX_TEXT_CHARACTERS = 5000
MAX_NAME_CHARACTERS = 40
# A text needs at least one character that is not a space.
NOT_ONLY_SPACES = r"\S"
# Every pack inside the limits above fits, as a file and as the form, so a pack
# that was saved can always be downloaded and uploaded again.
MAX_FILE_BYTES = 2 * 1024 * 1024
# The form around the file adds a little to the request, so the request may be a
# little bigger than the file. A file between the two gets our own message.
MAX_PACK_REQUEST_BYTES = MAX_FILE_BYTES + 16 * 1024
MAX_PACKS_EACH = 5
PACK_LIFETIME = timedelta(hours=24)
ONE_HOUR = timedelta(hours=1)
ANSWER_LABELS = {"human": "Human", "mixed": "Mixed", "ai": "AI"}
# A text gets the base, then a second for every so many letters.
PACES = {
    "quick": {"label": "Quick", "base_seconds": 5, "letters_per_second": 30},
    "normal": {"label": "Normal", "base_seconds": 10, "letters_per_second": 20},
    "slow": {"label": "Slow", "base_seconds": 15, "letters_per_second": 12},
}
FILE_FIELDS = ("name", "pace", "texts")
EMPTY_ROW = {"text": "", "answer": "human"}
EMPTY_PACK = {"name": "", "pace": "normal", "texts": [EMPTY_ROW]}
# What the form's templates need to draw its choices and its limits.
FORM_CHOICES = {
    "answers": ANSWER_LABELS,
    "paces": PACES,
    "max_texts": MAX_TEXTS,
    "max_text_characters": MAX_TEXT_CHARACTERS,
    "max_name_characters": MAX_NAME_CHARACTERS,
}
NOT_IN_A_FILE_NAME = re.compile(r"[^a-z0-9]+")

NO_FILE = "Choose a file."
NOT_A_JSON_FILE = "Not a .json file."
FILE_TOO_BIG = f"File too big. Max {MAX_FILE_BYTES // 1024 // 1024} MB."
BAD_FILE = "Not a pack file."
TOO_MANY_PACKS = f"{MAX_PACKS_EACH} packs max. Delete one first."
# What a pack must have, by where the problem is: the pack, or one of its texts.
PACK_RULES = {
    "name": f"Name: 1 to {MAX_NAME_CHARACTERS} characters.",
    "pace": "Pace must be Quick, Normal or Slow.",
    "texts": f"1 to {MAX_TEXTS} texts.",
}
TEXT_RULES = {
    "text": f"1 to {MAX_TEXT_CHARACTERS} characters.",
    "answer": "answer must be Human, Mixed or AI.",
}
TEXT_SHAPE = "needs text and answer, nothing else."

blueprint = Blueprint("packs", __name__)


def ignore_case(word):
    """A file may say AI, as the stamps do, or ai."""
    return word.lower() if isinstance(word, str) else word


class PackText(BaseModel):
    """One text in a pack, and who wrote it: human, mixed or AI."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    text: str = Field(
        min_length=1, max_length=MAX_TEXT_CHARACTERS, pattern=NOT_ONLY_SPACES
    )
    answer: Annotated[Literal[tuple(ANSWER_LABELS)], BeforeValidator(ignore_case)]


class Pack(BaseModel):
    """A pack as a player writes or uploads it: a name, a pace and its texts."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_NAME_CHARACTERS
        ),
    ]
    pace: Annotated[Literal[tuple(PACES)], BeforeValidator(ignore_case)]
    texts: list[PackText] = Field(min_length=1, max_length=MAX_TEXTS)


def packs_collection():
    """Return the packs collection of the app's database."""
    return current_app.config["MONGO_CLIENT"][DATABASE]["packs"]


def read_pack_form(form):
    """A browser sends a line break in a text box as two characters, so make it one."""
    texts = [text.replace("\r\n", "\n") for text in form.getlist("text")]
    rows = zip(texts, form.getlist("answer"))

    return {
        "name": form.get("name", ""),
        "pace": form.get("pace", ""),
        "texts": [{"text": text, "answer": answer} for text, answer in rows],
    }


def explain_bad_pack(error):
    """Name the first problem by where it is, such as Text 3, so it can be found."""
    errors = error.errors()
    first_error = errors[0]
    if (
        first_error["type"] == "extra_forbidden"
        and first_error["loc"][:1] == ("texts",)
        and first_error["loc"][-1:] == ("is_ai",)
    ):
        missing_answer = next(
            (
                item
                for item in errors[1:]
                if item["type"] == "missing"
                and item["loc"] == (*first_error["loc"][:-1], "answer")
            ),
            None,
        )
        first_error = missing_answer or first_error
    where = first_error["loc"]
    if where[:1] == ("texts",) and len(where) > 1:
        return f"Text {where[1] + 1}: {TEXT_RULES.get(where[-1], TEXT_SHAPE)}"
    if where:
        return PACK_RULES.get(where[0], BAD_FILE)

    return BAD_FILE


def keep_written_pack(written, username):
    """Check and save a pack from the form, or return why it was refused."""
    try:
        pack = Pack.model_validate(written)
    except ValidationError as error:
        return explain_bad_pack(error)

    return save_pack(pack.model_dump(), username)


def keep_pack_file(upload, username):
    """Check and save an uploaded pack file, or return why it was refused."""
    if upload is None or not upload.filename:
        return NO_FILE
    if not upload.filename.lower().endswith(".json"):
        return NOT_A_JSON_FILE

    # Notepad on Windows starts a file with a mark that JSON does not allow.
    contents = upload.read().removeprefix(codecs.BOM_UTF8)
    if len(contents) > MAX_FILE_BYTES:
        return FILE_TOO_BIG

    try:
        pack = Pack.model_validate_json(contents)
    except ValidationError as error:
        return explain_bad_pack(error)

    return save_pack(pack.model_dump(), username)


def save_pack(pack, username):
    """The indexes are made just before a pack is saved, as a Lounge's are."""
    packs = packs_collection()
    packs.create_index("delete_after", expireAfterSeconds=0)
    packs.create_index([("author_username", 1), ("slot", 1)], unique=True)

    return take_slot(pack, username)


def take_slot(pack, username):
    """A player has a few numbered slots, so two saves at once cannot go over."""
    packs = packs_collection()
    expired = {"author_username": username, "delete_after": {"$lte": now()}}
    packs.delete_many(expired)
    mine = {"author_username": username, "delete_after": now() + PACK_LIFETIME}
    for slot in range(MAX_PACKS_EACH):
        try:
            packs.insert_one({**pack, **mine, "slot": slot})
        except DuplicateKeyError:
            continue
        return None

    return TOO_MANY_PACKS


def read_pack_id(written):
    """Text that is not an id finds no pack, as an unknown id does."""
    try:
        return ObjectId(written)
    except InvalidId:
        return None


def find_pack(pack_id, username):
    """Only the author's own pack. MongoDB deletes old packs up to a minute late."""
    mine = {
        "_id": read_pack_id(pack_id),
        "author_username": username,
        "delete_after": {"$gt": now()},
    }

    return packs_collection().find_one(mine)


def find_my_pack(pack_id, username):
    """Return the player's own pack with this id, or stop with 404."""
    pack = find_pack(pack_id, username)
    if pack is None:
        abort(404)

    return pack


def list_packs(username):
    """Read without the text bodies. The newest pack is the one deleted last."""
    mine = {"author_username": username, "delete_after": {"$gt": now()}}
    found = packs_collection().find(mine, {"texts.text": 0})

    return [describe_pack(pack) for pack in found.sort("delete_after", -1)]


def describe_pack(pack):
    """Describe a pack for the player's list, with the time until it is deleted."""
    time_left = pack["delete_after"].replace(tzinfo=timezone.utc) - now()

    return {
        "id": str(pack["_id"]),
        "name": pack["name"],
        "pace": PACES[pack["pace"]]["label"],
        "size": count_texts(len(pack["texts"])),
        "time_left": describe_time_left(time_left),
    }


def count_texts(text_count):
    """Say how many texts there are, in the singular for one."""
    if text_count == 1:
        return "1 text"

    return f"{text_count} texts"


def describe_time_left(time_left):
    """Say how many whole hours are left, or that less than one is."""
    hours_left = int(time_left / ONE_HOUR)
    if hours_left == 0:
        return "under an hour left"
    if hours_left == 1:
        return "1 hour left"

    return f"{hours_left} hours left"


def write_pack_file(pack):
    """The same fields an upload takes, so the file can be uploaded again."""
    kept = {field: pack[field] for field in FILE_FIELDS}

    return json.dumps(kept, ensure_ascii=False, indent=2).encode()


def name_pack_file(name):
    """Only plain letters and numbers, so the name is safe in a response header."""
    plain_name = NOT_IN_A_FILE_NAME.sub("-", name.lower()).strip("-")

    return f"{plain_name or 'pack'}.json"


def render_new_pack(written, status=200, **messages):
    """Render the pack form with what was written and any message."""
    page = render_template("pack_new.html", pack=written, **FORM_CHOICES, **messages)

    return page, status


@blueprint.get("/packs/new")
@login_required
def show_new_pack():
    """Show an empty pack form with one blank row."""
    return render_new_pack(EMPTY_PACK)


@blueprint.get("/packs/row")
@login_required
def add_row():
    """Return one blank text row for htmx to add to the pack form."""
    return render_template("pack_row.html", row=EMPTY_ROW, **FORM_CHOICES)


@blueprint.delete("/packs/row")
@login_required
def remove_row():
    """htmx takes the row off the page itself. It only waits for an answer."""
    return ""


@blueprint.post("/packs")
@login_required
def write_pack():
    """Save a pack from the form, or show the form again with the problem."""
    request.max_content_length = MAX_PACK_REQUEST_BYTES
    written = read_pack_form(request.form)
    problem = keep_written_pack(written, session["username"])
    if problem:
        return render_new_pack(written, 400, error=problem)

    return redirect(url_for("lounges.show_lounges"))


@blueprint.get("/packs/<pack_id>/download")
@login_required
def download_pack(pack_id):
    """Send the player's own pack as a JSON file they can upload again."""
    pack = find_my_pack(pack_id, session["username"])
    file = io.BytesIO(write_pack_file(pack))
    file_name = name_pack_file(pack["name"])

    return send_file(
        file, mimetype="application/json", as_attachment=True, download_name=file_name
    )


@blueprint.post("/packs/<pack_id>/delete")
@login_required
def delete_pack(pack_id):
    """Delete the pack if it is the player's own, then go back to Peer Review."""
    mine = {"_id": read_pack_id(pack_id), "author_username": session["username"]}
    packs_collection().delete_one(mine)

    return redirect(url_for("lounges.show_lounges"))
