import io
import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from app.lounges import (
    BAD_TEXTS,
    FILE_TOO_BIG,
    LOUNGE_FULL,
    MAX_FILE_BYTES,
    NO_SUCH_LOUNGE,
    NOT_A_JSON_FILE,
)

TEXTS = [
    {"text": "Normalization reduces redundancy.", "is_ai": False},
    {"text": "Certainly, here is my reflection.", "is_ai": True},
]
CODE_IN_URL = re.compile(r"/lounges/([A-Z]{4})$")


def utc_now():
    """MongoDB gives back times in UTC with no time zone attached."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def lounges_in_database(app):
    return app.config["MONGO_CLIENT"]["homework"]["lounges"]


def upload(client, contents, filename="texts.json"):
    if not isinstance(contents, bytes):
        contents = json.dumps(contents).encode()
    data = {"texts": (io.BytesIO(contents), filename)}

    return client.post("/lounges", data=data, content_type="multipart/form-data")


def open_lounge(client, texts=None):
    response = upload(client, texts or TEXTS)

    return CODE_IN_URL.search(response.headers["Location"]).group(1)


def find_lounge(app, code):
    return lounges_in_database(app).find_one({"code": code}, {"_id": 0})


def lounge_guesses(app, username):
    players = app.config["MONGO_CLIENT"]["homework"]["players"]
    return players.find_one({"username": username})["stats"]["lounge_guesses"]


def join(client, code):
    return client.post("/lounges/join", data={"code": code})


def advance(client, code, phase, text_number):
    step = {"phase": phase, "text_number": text_number}
    return client.post(f"/lounges/{code}/advance", data=step)


def guess(client, code, choice):
    return client.post(f"/lounges/{code}/guess", data={"guess": choice})


def add_guests(app, code, count):
    guests = [{"username": f"guest-{i}", "guesses": {}} for i in range(count)]
    lounges_in_database(app).update_one({"code": code}, {"$set": {"players": guests}})


def test_host_uploads_texts_and_gets_a_four_letter_code(app, client, sign_in):
    sign_in("mei-chen")

    code = open_lounge(client)

    lounge = lounges_in_database(app).find_one({"code": code})
    assert lounge["host_username"] == "mei-chen"
    assert lounge["phase"] == "lobby"
    assert lounge["texts"] == TEXTS
    assert lounge["players"] == []
    assert f"<strong>{code}</strong>" in client.get(f"/lounges/{code}").text


def test_lounge_is_deleted_a_day_after_it_was_made(app, client, sign_in):
    sign_in("mei-chen")

    code = open_lounge(client)

    delete_after = lounges_in_database(app).find_one({"code": code})["delete_after"]
    a_day_from_now = utc_now() + timedelta(days=1)
    assert abs(delete_after - a_day_from_now) < timedelta(minutes=1)


def test_lounge_indexes_keep_codes_unique_and_delete_old_lounges(app, client, sign_in):
    sign_in("mei-chen")
    open_lounge(client)

    indexes = lounges_in_database(app).index_information()

    assert indexes["code_1"]["unique"] is True
    assert indexes["delete_after_1"]["expireAfterSeconds"] == 0


def test_two_lounges_get_different_codes(client, sign_in):
    sign_in("mei-chen")

    codes = {open_lounge(client) for _ in range(20)}

    assert len(codes) == 20


def test_file_of_exactly_one_mb_is_accepted(app, client, sign_in):
    sign_in("mei-chen")
    padding = " " * (MAX_FILE_BYTES - len(json.dumps(TEXTS).encode()))
    contents = (json.dumps(TEXTS) + padding).encode()

    response = upload(client, contents)

    assert len(contents) == MAX_FILE_BYTES
    assert response.status_code == 302
    assert lounges_in_database(app).count_documents({}) == 1


def test_file_over_one_mb_is_rejected(app, client, sign_in):
    sign_in("mei-chen")
    padding = " " * (MAX_FILE_BYTES + 1 - len(json.dumps(TEXTS).encode()))

    response = upload(client, (json.dumps(TEXTS) + padding).encode())

    assert response.status_code == 400
    assert FILE_TOO_BIG in response.text
    assert lounges_in_database(app).count_documents({}) == 0


def test_far_bigger_upload_is_refused_before_it_is_read(app, client, sign_in):
    sign_in("mei-chen")

    response = upload(client, b" " * (2 * MAX_FILE_BYTES))

    assert response.status_code == 413
    assert lounges_in_database(app).count_documents({}) == 0


def test_other_forms_keep_the_small_size_limit(client, sign_in):
    sign_in("mei-chen")

    response = client.post("/login", data={"username": "x" * (32 * 1024)})

    assert response.status_code == 413


@pytest.mark.parametrize(
    "texts",
    [
        [],
        [{"text": "a", "is_ai": False}] * 201,
        [{"text": "a" * 5001, "is_ai": False}],
        [{"text": "", "is_ai": False}],
        [{"text": "a", "is_ai": "yes"}],
        [{"text": "a"}],
        [{"text": "a", "is_ai": False, "answer": "human"}],
        {"text": "a", "is_ai": False},
        b"not json at all",
        b"\xff\xfe",
    ],
    ids=[
        "no_texts",
        "201_texts",
        "5001_characters",
        "empty_text",
        "is_ai_not_true_or_false",
        "is_ai_missing",
        "extra_field",
        "not_a_list",
        "not_json",
        "not_text",
    ],
)
def test_bad_texts_are_rejected(app, client, sign_in, texts):
    sign_in("mei-chen")

    response = upload(client, texts)

    assert response.status_code == 400
    assert BAD_TEXTS in response.text
    assert lounges_in_database(app).count_documents({}) == 0


def test_most_texts_and_longest_text_are_accepted(app, client, sign_in):
    sign_in("mei-chen")
    texts = [{"text": "a" * 5000, "is_ai": True}] * 200

    response = upload(client, texts)

    assert response.status_code == 302
    assert lounges_in_database(app).find_one()["texts"] == texts


@pytest.mark.parametrize("filename", ["texts.txt", "texts.json.exe", ""])
def test_only_json_files_are_accepted(app, client, sign_in, filename):
    sign_in("mei-chen")

    response = upload(client, TEXTS, filename=filename)

    assert response.status_code == 400
    assert NOT_A_JSON_FILE in response.text
    assert lounges_in_database(app).count_documents({}) == 0


def test_upload_with_no_file_is_rejected(client, sign_in):
    sign_in("mei-chen")

    response = client.post("/lounges", data={}, content_type="multipart/form-data")

    assert response.status_code == 400
    assert NOT_A_JSON_FILE in response.text


def test_uploaded_text_is_shown_as_plain_text(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client, [{"text": "<script>alert(1)</script>", "is_ai": True}])

    advance(client, code, "lobby", 1)

    page = client.get(f"/lounges/{code}").text
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_home_page_links_to_peer_review(client, sign_in):
    sign_in("mei-chen")

    assert '<a href="/lounges">Peer Review</a>' in client.get("/").text


def test_expired_lounge_is_gone_before_mongodb_deletes_it(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    lounges = lounges_in_database(app)
    # mongomock applies the TTL index when reading, so drop it to stand in for
    # MongoDB, which deletes expired documents up to a minute late.
    lounges.drop_index("delete_after_1")
    expired = {"$set": {"delete_after": utc_now() - timedelta(seconds=1)}}
    lounges.update_one({"code": code}, expired)

    assert client.get(f"/lounges/{code}").status_code == 404


def test_lounges_page_has_the_upload_form(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/lounges").text

    assert 'enctype="multipart/form-data"' in page
    assert '<input type="file" name="texts"' in page


def test_guest_joins_with_the_code(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("kai-lee")

    response = join(client, f" {code.lower()} ")

    assert response.headers["Location"] == f"/lounges/{code}"
    assert find_lounge(app, code)["players"] == [{"username": "kai-lee", "guesses": {}}]
    assert "<td>kai-lee</td><td>0</td>" in client.get(f"/lounges/{code}").text


def test_unknown_code_is_refused(client, sign_in):
    sign_in("kai-lee")

    response = join(client, "ZZZZ")

    assert response.status_code == 400
    assert NO_SUCH_LOUNGE in response.text


def test_thirtieth_guest_joins_and_thirty_first_is_refused(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    add_guests(app, code, 29)
    sign_in("guest-30")
    assert join(client, code).status_code == 302
    sign_in("guest-31")

    response = join(client, code)

    assert response.status_code == 400
    assert LOUNGE_FULL in response.text
    assert len(find_lounge(app, code)["players"]) == 30


def test_joining_twice_adds_the_guest_once(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("kai-lee")

    join(client, code)
    response = join(client, code)

    assert response.headers["Location"] == f"/lounges/{code}"
    assert len(find_lounge(app, code)["players"]) == 1


def test_host_does_not_join_as_a_guest(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    response = join(client, code)

    assert response.headers["Location"] == f"/lounges/{code}"
    assert find_lounge(app, code)["players"] == []


def test_guest_can_join_after_the_start(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    join(client, code)

    assert guest_names_in(app, code) == ["kai-lee"]


def guest_names_in(app, code):
    return [guest["username"] for guest in find_lounge(app, code)["players"]]


def test_finished_lounge_cannot_be_joined(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    lounges_in_database(app).update_one({"code": code}, {"$set": {"phase": "finished"}})
    sign_in("kai-lee")

    response = join(client, code)

    assert response.status_code == 400
    assert NO_SUCH_LOUNGE in response.text
    assert guest_names_in(app, code) == []


def test_only_the_host_and_guests_can_see_a_lounge(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("stranger")

    page = client.get(f"/lounges/{code}")
    view = client.get(f"/lounges/{code}/view")

    assert page.status_code == 404
    assert view.status_code == 286
    assert "This Lounge has closed." in view.text
    assert code not in view.text


def test_polling_stops_when_the_lounge_is_gone(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    lounges_in_database(app).delete_one({"code": code})

    response = client.get(f"/lounges/{code}/view")

    assert response.status_code == 286
    assert "hx-trigger" not in response.text
    assert "This Lounge has closed." in response.text


def test_expired_lounge_cannot_be_joined(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    lounges = lounges_in_database(app)
    lounges.drop_index("delete_after_1")
    expired = {"$set": {"delete_after": utc_now() - timedelta(seconds=1)}}
    lounges.update_one({"code": code}, expired)
    sign_in("kai-lee")

    response = join(client, code)

    assert response.status_code == 400
    assert NO_SUCH_LOUNGE in response.text


def test_lobby_asks_for_its_view_every_two_seconds(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    page = client.get(f"/lounges/{code}").text

    assert f'hx-get="/lounges/{code}/view" hx-trigger="every 2s"' in page


def test_view_tells_htmx_to_stop_once_the_lounge_is_finished(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    assert client.get(f"/lounges/{code}/view").status_code == 200
    lounges_in_database(app).update_one({"code": code}, {"$set": {"phase": "finished"}})

    response = client.get(f"/lounges/{code}/view")

    assert response.status_code == 286
    assert "hx-trigger" not in response.text


def test_no_answer_is_in_the_page_before_the_reveal(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client, [{"text": "Certainly, here it is.", "is_ai": True}])
    sign_in("kai-lee")
    join(client, code)
    lobby = client.get(f"/lounges/{code}/view").text
    sign_in("mei-chen")
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    guess(client, code, "ai")

    guessing = client.get(f"/lounges/{code}/view").text

    sign_in("mei-chen")
    host_guessing = client.get(f"/lounges/{code}/view").text
    for page in (lobby, guessing, host_guessing):
        assert "Written by" not in page
        assert "<strong>AI</strong>" not in page
        assert "<td>kai-lee</td><td>0</td>" in page
    assert "Certainly, here it is." not in lobby
    assert "Certainly, here it is." in guessing


def test_joining_keeps_the_lounge_alive_for_another_day(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    soon = {"$set": {"delete_after": utc_now() + timedelta(minutes=5)}}
    lounges_in_database(app).update_one({"code": code}, soon)
    sign_in("kai-lee")

    join(client, code)

    delete_after = find_lounge(app, code)["delete_after"]
    assert delete_after - utc_now() > timedelta(hours=23)


@pytest.fixture(name="lounge_with_two_guests")
def make_lounge_with_two_guests(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    for guest_name in ("kai-lee", "lena-park"):
        sign_in(guest_name)
        join(client, code)
    sign_in("mei-chen")

    return code


def test_host_starts_and_everyone_sees_the_first_text(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests

    advance(client, code, "lobby", 1)

    assert find_lounge(app, code)["phase"] == "guessing"
    sign_in("kai-lee")
    page = client.get(f"/lounges/{code}").text
    assert "Normalization reduces redundancy." in page
    assert "Text 1 of 2" in page


@pytest.mark.parametrize("phase", ["lobby", "guessing"])
def test_a_guest_cannot_start_or_advance(
    app, client, sign_in, lounge_with_two_guests, phase
):
    code = lounge_with_two_guests
    lounges_in_database(app).update_one({"code": code}, {"$set": {"phase": phase}})
    sign_in("kai-lee")

    response = advance(client, code, phase, 1)

    assert response.status_code == 403
    assert find_lounge(app, code)["phase"] == phase


def test_a_stranger_cannot_advance(app, client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    sign_in("stranger")

    assert advance(client, code, "lobby", 1).status_code == 404
    assert find_lounge(app, code)["phase"] == "lobby"


def test_a_double_next_cannot_skip_a_reveal(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    advance(client, code, "lobby", 1)

    advance(client, code, "guessing", 1)
    advance(client, code, "guessing", 1)

    lounge = find_lounge(app, code)
    assert (lounge["phase"], lounge["text_number"]) == ("revealed", 1)


@pytest.mark.parametrize(
    "step",
    [
        {"phase": "finished", "text_number": 1},
        {"phase": "lobby", "text_number": "x"},
        {"phase": "lobby", "text_number": "9" * 5000},
        {},
    ],
    ids=["finished", "not_a_number", "far_too_long", "missing"],
)
def test_a_step_that_makes_no_sense_is_refused(client, lounge_with_two_guests, step):
    code = lounge_with_two_guests

    response = client.post(f"/lounges/{code}/advance", data=step)

    assert response.status_code == 400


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


def test_reveal_shows_the_answer_and_scores_each_correct_guess(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)

    page = client.get(f"/lounges/{code}").text

    assert "Written by: <strong>AI</strong>" in page
    assert "<td>kai-lee</td><td>2</td>" in page
    assert "<td>lena-park</td><td>0</td>" in page


def test_finishing_adds_to_each_guests_lounge_guesses(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)

    advance(client, code, "revealed", 2)
    advance(client, code, "revealed", 2)

    assert find_lounge(app, code)["phase"] == "finished"
    assert lounge_guesses(app, "kai-lee") == {"correct": 2, "total": 2}
    assert lounge_guesses(app, "lena-park") == {"correct": 0, "total": 1}
    assert lounge_guesses(app, "mei-chen") == {"correct": 0, "total": 0}


def test_the_host_does_not_guess(client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)

    response = guess(client, code, "ai")

    assert response.status_code == 403
    assert "Who wrote this?" not in client.get(f"/lounges/{code}").text


def test_a_guess_must_be_human_or_ai(app, client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    response = guess(client, code, "maybe")

    assert response.status_code == 400
    assert find_lounge(app, code)["players"][0]["guesses"] == {}


@pytest.mark.parametrize("phase", ["lobby", "revealed"])
def test_a_guess_only_counts_while_guessing(
    app, client, sign_in, lounge_with_two_guests, phase
):
    code = lounge_with_two_guests
    lounges_in_database(app).update_one({"code": code}, {"$set": {"phase": phase}})
    sign_in("kai-lee")

    guess(client, code, "human")

    assert find_lounge(app, code)["players"][0]["guesses"] == {}


def test_a_guest_sees_their_own_guess(client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    guess(client, code, "ai")

    assert "You picked: AI" in client.get(f"/lounges/{code}").text


def test_the_host_sees_how_many_guests_have_guessed(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    guess(client, code, "ai")
    sign_in("mei-chen")

    assert "1 of 2 guests have guessed." in client.get(f"/lounges/{code}").text


def test_an_unchanged_view_is_not_sent_again(client, lounge_with_two_guests):
    code = lounge_with_two_guests
    page = client.get(f"/lounges/{code}").text
    seen = re.search(r'"seen": "([0-9a-f]+)"', page).group(1)

    unchanged = client.get(f"/lounges/{code}/view", query_string={"seen": seen})
    advance(client, code, "lobby", 1)
    changed = client.get(f"/lounges/{code}/view", query_string={"seen": seen})

    assert unchanged.status_code == 204
    assert unchanged.text == ""
    assert changed.status_code == 200
    assert "Text 1 of 2" in changed.text


def test_a_guests_screen_does_not_redraw_when_another_guest_guesses(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    seen = re.search(r'"seen": "([0-9a-f]+)"', client.get(f"/lounges/{code}").text)
    sign_in("lena-park")
    guess(client, code, "ai")
    sign_in("kai-lee")

    response = client.get(f"/lounges/{code}/view", query_string={"seen": seen.group(1)})

    assert response.status_code == 204


def test_the_host_is_told_to_press_start(client, lounge_with_two_guests):
    page = client.get(f"/lounges/{lounge_with_two_guests}").text

    assert "Press Start when your guests are here. Guests here: 2 of 30." in page
    assert "Waiting for the host" not in page


def expire_soon(app, code, phase):
    soon = {"$set": {"phase": phase, "delete_after": utc_now() + timedelta(minutes=5)}}
    lounges_in_database(app).update_one({"code": code}, soon)


def has_a_day_left(app, code):
    return find_lounge(app, code)["delete_after"] - utc_now() > timedelta(hours=23)


def test_starting_keeps_the_lounge_alive(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    expire_soon(app, code, "lobby")

    advance(client, code, "lobby", 1)

    assert has_a_day_left(app, code)


def test_next_keeps_the_lounge_alive(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    expire_soon(app, code, "guessing")

    advance(client, code, "guessing", 1)

    assert has_a_day_left(app, code)


def test_guessing_keeps_the_lounge_alive(app, client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    expire_soon(app, code, "guessing")
    sign_in("kai-lee")

    guess(client, code, "ai")

    assert has_a_day_left(app, code)
