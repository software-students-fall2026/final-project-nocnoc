"""Tests for text packs: the form, uploads, limits, slots and downloads."""

import codecs
import json
from datetime import timedelta

import pytest
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError

from app.lounges import NO_SUCH_PACK
from app.packs import (
    BAD_FILE,
    FILE_TOO_BIG,
    MAX_FILE_BYTES,
    NO_FILE,
    NOT_A_JSON_FILE,
    TOO_MANY_PACKS,
    explain_bad_pack,
    name_pack_file,
)
from tests.lounge_helpers import (
    PACK,
    TEXTS,
    make_pack,
    packs_in_database,
    save_pack,
    upload,
    utc_now,
)

# The biggest pack the limits allow, in letters that take 4 bytes each.
BIGGEST_PACK = make_pack([{"text": "😀" * 5000, "answer": "mixed"}] * 60)


def write_pack(client, pack):
    """Send the form for a new pack, one text box and answer for each text."""
    form = {
        "name": pack["name"],
        "pace": pack["pace"],
        "text": [text["text"] for text in pack["texts"]],
        "answer": [text["answer"] for text in pack["texts"]],
    }

    return client.post("/packs", data=form, content_type="multipart/form-data")


def stored_packs(app):
    """List the stored packs without the database id and the slot."""
    return list(packs_in_database(app).find({}, {"_id": 0, "slot": 0}))


def expire_packs(app):
    """mongomock hides documents past a TTL index's time, as MongoDB may not yet."""
    packs = packs_in_database(app)
    packs.drop_index("delete_after_1")
    packs.update_many({}, {"$set": {"delete_after": utc_now() - timedelta(seconds=1)}})


# Saving a pack (#62, #69)


def test_a_pack_written_in_the_form_is_saved(app, client, sign_in):
    sign_in("mei-chen")

    response = write_pack(client, PACK)

    assert response.headers["Location"] == "/lounges"
    saved = stored_packs(app)
    assert [{**pack, "delete_after": None} for pack in saved] == [
        {**PACK, "author_username": "mei-chen", "delete_after": None}
    ]


def test_a_pack_lasts_twenty_four_hours(app, client, sign_in):
    sign_in("mei-chen")

    write_pack(client, PACK)

    time_left = stored_packs(app)[0]["delete_after"] - utc_now()
    assert abs(time_left - timedelta(hours=24)) < timedelta(seconds=5)


def test_pack_indexes_delete_old_packs_and_count_slots(app, client, sign_in):
    sign_in("mei-chen")
    write_pack(client, PACK)

    indexes = packs_in_database(app).index_information()

    assert indexes["delete_after_1"]["expireAfterSeconds"] == 0
    assert indexes["author_username_1_slot_1"]["unique"] is True


def test_the_form_turns_a_browsers_line_breaks_into_one(app, client, sign_in):
    sign_in("mei-chen")

    write_pack(client, make_pack([{"text": "one\r\ntwo", "answer": "human"}]))

    assert stored_packs(app)[0]["texts"][0]["text"] == "one\ntwo"


def test_the_name_is_saved_without_spaces_around_it(app, client, sign_in):
    sign_in("mei-chen")

    write_pack(client, make_pack(name="  Haiku  "))

    assert stored_packs(app)[0]["name"] == "Haiku"


NAME_RULE = "Name: 1 to 40 characters."
PACE_RULE = "Pace must be Quick, Normal or Slow."
TEXT_COUNT_RULE = "1 to 60 texts."
TEXT_1_LENGTH_RULE = "Text 1: 1 to 5000 characters."
TEXT_1_ANSWER_RULE = "Text 1: answer must be Human, Mixed or AI."
TEXT_2_ANSWER_RULE = "Text 2: answer must be Human, Mixed or AI."
TEXT_1_SHAPE_RULE = "Text 1: needs text and answer, nothing else."


@pytest.mark.parametrize(
    "pack, problem",
    [
        (make_pack(name=""), NAME_RULE),
        (make_pack(name="   "), NAME_RULE),
        (make_pack(name="x" * 41), NAME_RULE),
        (make_pack(pace="fast"), PACE_RULE),
        (make_pack([{"text": "", "answer": "human"}]), TEXT_1_LENGTH_RULE),
        (make_pack([{"text": " \n\t ", "answer": "human"}]), TEXT_1_LENGTH_RULE),
        (make_pack([{"text": "a" * 5001, "answer": "human"}]), TEXT_1_LENGTH_RULE),
        (make_pack([TEXTS[0], {"text": "a", "answer": "robot"}]), TEXT_2_ANSWER_RULE),
        (make_pack([{"text": "a", "answer": "human"}] * 61), TEXT_COUNT_RULE),
    ],
    ids=[
        "no_name",
        "blank_name",
        "41_letter_name",
        "unknown_pace",
        "empty_text",
        "only_spaces",
        "5001_letters",
        "unknown_answer",
        "61_texts",
    ],
)
def test_a_form_outside_the_limits_names_the_problem_and_is_kept(
    app, client, sign_in, pack, problem
):
    sign_in("mei-chen")

    response = write_pack(client, pack)

    assert response.status_code == 400
    assert f'<div class="message-box" role="alert">{problem}</div>' in response.text
    assert 'name="pace"' in response.text
    assert not stored_packs(app)


def test_a_form_with_no_texts_is_refused(app, client, sign_in):
    sign_in("mei-chen")
    form = {"name": "Empty", "pace": "normal"}

    response = client.post("/packs", data=form, content_type="multipart/form-data")

    assert response.status_code == 400
    assert not stored_packs(app)


def test_a_refused_form_shows_what_was_written_as_plain_text(client, sign_in):
    sign_in("mei-chen")
    written = make_pack([{"text": "<script>alert(1)</script>", "answer": "ai"}])

    page = write_pack(client, {**written, "name": ""}).text

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;</textarea>" in page
    assert '<option value="ai" selected>AI</option>' in page


def test_the_biggest_pack_fits_through_the_form(app, client, sign_in):
    sign_in("mei-chen")

    response = write_pack(client, BIGGEST_PACK)

    assert response.status_code == 302
    assert stored_packs(app)[0]["texts"] == BIGGEST_PACK["texts"]


def test_the_form_starts_with_one_empty_text(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/packs/new").text

    assert page.count('<li class="pack-row">') == 1
    assert (
        '<textarea name="text" rows="5" maxlength="5000" required></textarea>' in page
    )
    assert '<option value="normal" selected>Normal</option>' in page


def test_the_form_adds_and_removes_text_boxes_without_sending_them(client, sign_in):
    sign_in("mei-chen")

    form = client.get("/packs/new").text
    added = client.get("/packs/row")
    removed = client.delete("/packs/row")

    assert 'hx-get="/packs/row" hx-target="#pack-rows" hx-swap="beforeend"' in form
    assert 'hx-delete="/packs/row" hx-target="closest .pack-row"' in form
    assert form.count('hx-params="none"') == 2
    assert added.text.strip().startswith('<li class="pack-row">')
    assert removed.status_code == 200
    assert removed.text == ""


# Uploading a pack file (#62, #69)


def test_an_uploaded_pack_is_saved(app, client, sign_in):
    sign_in("mei-chen")

    response = upload(client, PACK)

    assert response.headers["Location"] == "/lounges"
    assert stored_packs(app)[0]["texts"] == TEXTS


@pytest.mark.parametrize(
    "contents, problem",
    [
        ([{"text": "a", "is_ai": False}], BAD_FILE),
        (
            {**PACK, "texts": [TEXTS[0], {"text": "a", "is_ai": True}]},
            TEXT_2_ANSWER_RULE,
        ),
        (
            {
                **PACK,
                "texts": [
                    {"text": "a", "answer": "robot"},
                    {"text": "b", "is_ai": True},
                ],
            },
            TEXT_1_ANSWER_RULE,
        ),
        ({**PACK, "texts": []}, TEXT_COUNT_RULE),
        ({**PACK, "texts": [{"text": "a", "answer": "human"}] * 61}, TEXT_COUNT_RULE),
        (
            {**PACK, "texts": [{"text": "a" * 5001, "answer": "human"}]},
            TEXT_1_LENGTH_RULE,
        ),
        ({**PACK, "texts": [{"text": "   ", "answer": "human"}]}, TEXT_1_LENGTH_RULE),
        ({**PACK, "texts": ["a", "b"]}, TEXT_1_SHAPE_RULE),
        ({**PACK, "texts": [{**TEXTS[0], "author": "me"}]}, TEXT_1_SHAPE_RULE),
        ({**PACK, "pace": None}, PACE_RULE),
        ({**PACK, "slot": 0}, BAD_FILE),
        ({key: value for key, value in PACK.items() if key != "name"}, NAME_RULE),
        (b"not json at all", BAD_FILE),
        (b"\xff\xfe", BAD_FILE),
    ],
    ids=[
        "old_list_of_texts",
        "old_is_ai",
        "first_error_before_old_is_ai",
        "no_texts",
        "61_texts",
        "5001_letters",
        "only_spaces",
        "texts_as_plain_strings",
        "extra_field_in_a_text",
        "no_pace",
        "extra_field",
        "no_name",
        "not_json",
        "not_text",
    ],
)
def test_a_file_that_is_not_a_pack_names_the_problem(
    app, client, sign_in, contents, problem
):
    sign_in("mei-chen")

    response = upload(client, contents)

    assert response.status_code == 400
    assert f'<div class="message-box" role="alert">{problem}</div>' in response.text
    assert not stored_packs(app)


def test_legacy_ai_field_reports_the_missing_answer_for_the_same_text():
    error = ValidationError.from_exception_data(
        "Pack",
        [
            {
                "type": "extra_forbidden",
                "loc": ("texts", 0, "is_ai"),
                "input": False,
            },
            {
                "type": "missing",
                "loc": ("texts", 0, "answer"),
                "input": None,
            },
        ],
    )

    assert explain_bad_pack(error) == TEXT_1_ANSWER_RULE


def test_a_file_may_write_the_answer_and_pace_in_capitals(app, client, sign_in):
    sign_in("mei-chen")
    texts = [{"text": "a", "answer": "AI"}, {"text": "b", "answer": "Mixed"}]

    response = upload(client, {**PACK, "pace": "Quick", "texts": texts})

    assert response.status_code == 302
    assert stored_packs(app)[0]["pace"] == "quick"
    assert [text["answer"] for text in stored_packs(app)[0]["texts"]] == ["ai", "mixed"]


def test_the_example_file_uploads_as_a_pack(app, client, sign_in):
    sign_in("mei-chen")
    example = client.get("/static/example-pack.json")

    response = upload(client, example.get_data())

    assert response.status_code == 302
    assert [text["answer"] for text in stored_packs(app)[0]["texts"]] == [
        "human",
        "mixed",
        "ai",
    ]
    assert 'href="/static/example-pack.json" download' in client.get("/lounges").text


def test_a_file_saved_by_notepad_is_accepted(app, client, sign_in):
    """Notepad on Windows starts a UTF-8 file with a byte order mark."""
    sign_in("mei-chen")

    response = upload(client, codecs.BOM_UTF8 + json.dumps(PACK).encode())

    assert response.status_code == 302
    assert stored_packs(app)[0]["texts"] == TEXTS


@pytest.mark.parametrize("filename", ["pack.txt", "pack.json.exe"])
def test_only_json_files_are_accepted(app, client, sign_in, filename):
    sign_in("mei-chen")

    response = upload(client, PACK, filename=filename)

    assert response.status_code == 400
    assert NOT_A_JSON_FILE in response.text
    assert not stored_packs(app)


def test_an_upload_with_no_file_is_refused(client, sign_in):
    sign_in("mei-chen")

    response = client.post("/packs/upload", content_type="multipart/form-data")
    unchosen = upload(client, b"", filename="")

    assert response.status_code == unchosen.status_code == 400
    assert NO_FILE in response.text
    assert NO_FILE in unchosen.text


def test_a_file_at_the_size_limit_is_accepted(app, client, sign_in):
    sign_in("mei-chen")
    contents = json.dumps(PACK).encode()

    response = upload(client, contents + b" " * (MAX_FILE_BYTES - len(contents)))

    assert response.status_code == 302
    assert len(stored_packs(app)) == 1


def test_a_file_over_the_size_limit_is_refused(app, client, sign_in):
    sign_in("mei-chen")
    contents = json.dumps(PACK).encode()

    response = upload(client, contents + b" " * (MAX_FILE_BYTES + 1 - len(contents)))

    assert response.status_code == 400
    assert FILE_TOO_BIG in response.text
    assert not stored_packs(app)


def test_a_far_bigger_upload_is_refused_before_it_is_read(app, client, sign_in):
    sign_in("mei-chen")

    response = upload(client, b" " * (2 * MAX_FILE_BYTES))

    assert response.status_code == 413
    assert not stored_packs(app)


def test_other_forms_keep_the_small_size_limit(client, sign_in):
    sign_in("mei-chen")

    response = client.post("/lounges/join", data={"code": "1" * (32 * 1024)})

    assert response.status_code == 413


# The list of packs (#69)


def test_a_player_sees_only_their_own_packs_newest_first(client, sign_in):
    sign_in("mei-chen")
    save_pack(client, make_pack(name="Older"))
    save_pack(client, make_pack(name="Newer"))
    sign_in("kai-lee")
    save_pack(client, make_pack(name="Kai's pack"))
    sign_in("mei-chen")

    page = client.get("/lounges").text

    assert page.index("Newer") < page.index("Older")
    assert "Kai&#39;s pack" not in page
    assert "<span>2 of 5</span>" in page
    assert "2 texts &middot; Normal &middot; 23 hours left" in page


def test_the_list_shows_no_text_and_no_answer(client, sign_in):
    sign_in("mei-chen")
    save_pack(client, make_pack([{"text": "A secret text.", "answer": "mixed"}]))

    page = client.get("/lounges").text

    assert "A secret text." not in page
    assert "Mixed" not in page
    assert "1 text &middot;" in page


def test_the_list_reads_no_text_bodies(app, client, sign_in, monkeypatch):
    sign_in("mei-chen")
    save_pack(client)
    real_find = type(packs_in_database(app)).find
    projections = []

    def find_and_keep_projection(collection, *args, **kwargs):
        if collection.name == "packs":
            projections.append(args[1] if len(args) > 1 else None)
        return real_find(collection, *args, **kwargs)

    monkeypatch.setattr(type(packs_in_database(app)), "find", find_and_keep_projection)

    client.get("/lounges")

    assert len(projections) == 1
    assert projections[0]["texts.text"] == 0


def test_an_empty_list_asks_for_the_first_pack(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/lounges").text

    assert "No packs yet." in page
    assert "<span>0 of 5</span>" in page


def test_an_old_pack_is_gone_before_mongodb_deletes_it(app, client, sign_in):
    sign_in("mei-chen")
    pack_id = save_pack(client)

    expire_packs(app)

    assert pack_id not in client.get("/lounges").text
    assert client.get(f"/packs/{pack_id}/download").status_code == 404


@pytest.mark.parametrize(
    "minutes, time_left",
    [(40, "under an hour left"), (90, "1 hour left"), (150, "2 hours left")],
)
def test_a_pack_says_how_long_it_has_left(app, client, sign_in, minutes, time_left):
    sign_in("mei-chen")
    save_pack(client)
    packs = packs_in_database(app)
    packs.drop_index("delete_after_1")
    later = utc_now() + timedelta(minutes=minutes)
    packs.update_many({}, {"$set": {"delete_after": later}})

    page = client.get("/lounges").text

    assert f"&middot; {time_left}" in page
    assert "pack-new" not in page


# Keeping and deleting packs (#69)


def test_a_player_keeps_at_most_five_packs(app, client, sign_in):
    sign_in("mei-chen")
    for _ in range(5):
        save_pack(client)

    response = upload(client, PACK)

    assert response.status_code == 400
    assert TOO_MANY_PACKS in response.text
    assert len(stored_packs(app)) == 5


def test_a_save_takes_the_next_free_slot(app, client, sign_in):
    """Another save may take a slot between this one's checks, so it tries the next."""
    sign_in("mei-chen")
    taken = {**PACK, "author_username": "mei-chen", "slot": 0}
    packs_in_database(app).insert_one(
        taken | {"delete_after": utc_now() + timedelta(hours=1)}
    )

    save_pack(client)

    slots = packs_in_database(app).distinct("slot", {"author_username": "mei-chen"})
    assert sorted(slots) == [0, 1]


def test_two_saves_at_once_cannot_take_the_same_slot(app, client, sign_in):
    sign_in("mei-chen")
    save_pack(client)
    taken = {**PACK, "author_username": "mei-chen", "slot": 0}

    with pytest.raises(DuplicateKeyError):
        packs_in_database(app).insert_one(taken)


def test_an_old_pack_frees_its_slot(app, client, sign_in):
    sign_in("mei-chen")
    for _ in range(5):
        save_pack(client)
    expire_packs(app)

    response = upload(client, PACK)

    assert response.status_code == 302
    assert len(stored_packs(app)) == 1


def test_the_author_downloads_a_pack_that_uploads_again_unchanged(app, client, sign_in):
    sign_in("mei-chen")
    pack_id = save_pack(client, BIGGEST_PACK | {"name": "Emoji, all 60!"})

    download = client.get(f"/packs/{pack_id}/download")
    client.post(f"/packs/{pack_id}/delete")
    upload(client, download.data, filename="emoji-all-60.json")

    assert download.mimetype == "application/json"
    assert download.headers["Content-Disposition"] == (
        "attachment; filename=emoji-all-60.json"
    )
    assert json.loads(download.data) == BIGGEST_PACK | {"name": "Emoji, all 60!"}
    assert len(download.data) <= MAX_FILE_BYTES
    assert stored_packs(app)[0]["texts"] == BIGGEST_PACK["texts"]


def test_only_the_author_can_see_play_download_or_delete_a_pack(app, client, sign_in):
    sign_in("mei-chen")
    pack_id = save_pack(client)
    sign_in("kai-lee")

    page = client.get("/lounges").text
    download = client.get(f"/packs/{pack_id}/download")
    client.post(f"/packs/{pack_id}/delete")
    play = client.post("/lounges", data={"pack": pack_id})

    assert pack_id not in page
    assert download.status_code == 404
    assert len(stored_packs(app)) == 1
    assert play.status_code == 400
    assert NO_SUCH_PACK in play.text


def test_the_author_deletes_a_pack(app, client, sign_in):
    sign_in("mei-chen")
    pack_id = save_pack(client)

    response = client.post(f"/packs/{pack_id}/delete")

    assert response.headers["Location"] == "/lounges"
    assert not stored_packs(app)


@pytest.mark.parametrize("pack_id", ["not-an-id", "0" * 24])
def test_an_unknown_pack_is_not_found(client, sign_in, pack_id):
    sign_in("mei-chen")

    assert client.get(f"/packs/{pack_id}/download").status_code == 404
    assert client.post(f"/packs/{pack_id}/delete").status_code == 302


@pytest.mark.parametrize(
    "name, file_name",
    [
        ("Sprint retros, fall 2026", "sprint-retros-fall-2026.json"),
        ('Quotes "and" \\ slashes', "quotes-and-slashes.json"),
        ("😀😀", "pack.json"),
    ],
    ids=["words", "quotes_and_slashes", "no_plain_letters"],
)
def test_a_downloaded_file_is_named_after_its_pack(name, file_name):
    assert name_pack_file(name) == file_name
