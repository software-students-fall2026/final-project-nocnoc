import json
from datetime import timedelta

import mongomock
import pytest
from werkzeug.exceptions import ServiceUnavailable

from app.lounges import (
    BAD_TEXTS,
    FILE_TOO_BIG,
    LOUNGE_FULL,
    MAX_FILE_BYTES,
    NO_SUCH_LOUNGE,
    NOT_A_JSON_FILE,
    create_lounge,
    find_lounge,
)
from tests.lounge_helpers import (
    lounges_in_database,
    stored_lounge,
    time_left,
    set_lounge,
    expire,
    upload,
    open_lounge,
    join,
    advance,
    guess,
    add_guests,
    guest_names_in,
    card,
    version_on,
    TEXTS,
)

# Opening a Lounge (#39)


def test_host_uploads_texts_and_gets_an_eight_digit_code(app, client, sign_in):
    sign_in("mei-chen")

    code = open_lounge(client)

    lounge = stored_lounge(app, code)
    assert lounge["host_username"] == "mei-chen"
    assert lounge["phase"] == "lobby"
    assert lounge["texts"] == TEXTS
    assert lounge["players"] == []
    assert lounge["version"] == 1
    assert f"<strong>{code}</strong>" in client.get(f"/lounges/{code}").text


def test_a_lounge_that_never_starts_closes_after_fifteen_minutes(app, client, sign_in):
    sign_in("mei-chen")

    code = open_lounge(client)

    assert abs(time_left(app, code) - timedelta(minutes=15)) < timedelta(seconds=5)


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


def test_a_code_in_use_is_skipped_for_the_next_one(app):
    with app.app_context():
        create_lounge("mei-chen", TEXTS, ["11111111"])

        code = create_lounge("kai-lee", TEXTS, ["11111111", "22222222"])

    assert code == "22222222"
    assert stored_lounge(app, "22222222")["host_username"] == "kai-lee"
    assert stored_lounge(app, "11111111")["host_username"] == "mei-chen"


def test_when_every_code_is_in_use_the_host_is_asked_to_try_again(app):
    with app.app_context():
        create_lounge("mei-chen", TEXTS, ["11111111"])

        with pytest.raises(ServiceUnavailable):
            create_lounge("kai-lee", TEXTS, ["11111111", "11111111", "11111111"])


def test_opening_a_lounge_closes_the_hosts_other_lounge(app, client, sign_in):
    sign_in("kai-lee")
    other_host = open_lounge(client)
    sign_in("mei-chen")
    first = open_lounge(client)

    second = open_lounge(client)

    with app.app_context():
        assert find_lounge(first) is None
        assert find_lounge(second) is not None
        assert find_lounge(other_host) is not None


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


def test_lounges_page_has_the_upload_and_join_forms(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/lounges").text

    assert 'enctype="multipart/form-data"' in page
    assert '<input type="file" name="texts"' in page
    assert 'name="code" value="" inputmode="numeric"' in page


def test_expired_lounge_is_gone_before_mongodb_deletes_it(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    expire(app, code)

    assert client.get(f"/lounges/{code}").status_code == 404


# Joining and polling (#40)


def test_guest_joins_with_the_code_even_with_a_space_in_it(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("kai-lee")

    response = join(client, f" {code[:4]} {code[4:]} ")

    assert response.headers["Location"] == f"/lounges/{code}"
    assert stored_lounge(app, code)["players"] == [
        {"username": "kai-lee", "guesses": {}}
    ]
    assert card("kai-lee", 0, "") in client.get(f"/lounges/{code}").text


@pytest.mark.parametrize("code", ["12345678", "not-a-code", "1234567", "123456789"])
def test_unknown_code_is_refused(client, sign_in, code):
    sign_in("kai-lee")

    response = join(client, code)

    assert response.status_code == 400
    assert NO_SUCH_LOUNGE in response.text


def test_only_an_eight_digit_code_is_looked_up(app, client, sign_in):
    with app.app_context():
        create_lounge("mei-chen", TEXTS, ["abcd1234"])
    sign_in("kai-lee")

    response = join(client, "abcd1234")

    assert response.status_code == 400
    assert NO_SUCH_LOUNGE in response.text


def test_tenth_guest_joins_and_eleventh_is_refused(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    add_guests(app, code, 9)
    sign_in("guest-10")
    assert join(client, code).status_code == 302
    sign_in("guest-11")

    response = join(client, code)

    assert response.status_code == 400
    assert LOUNGE_FULL in response.text
    assert len(stored_lounge(app, code)["players"]) == 10


def test_joining_twice_adds_the_guest_once(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("kai-lee")

    join(client, code)
    response = join(client, code)

    assert response.headers["Location"] == f"/lounges/{code}"
    assert len(stored_lounge(app, code)["players"]) == 1


def test_host_does_not_join_as_a_guest(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    response = join(client, code)

    assert response.headers["Location"] == f"/lounges/{code}"
    assert stored_lounge(app, code)["players"] == []


def test_guest_can_join_after_the_start(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    join(client, code)

    assert guest_names_in(app, code) == ["kai-lee"]


def test_finished_lounge_cannot_be_joined(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    set_lounge(app, code, phase="finished")
    sign_in("kai-lee")

    response = join(client, code)

    assert response.status_code == 400
    assert NO_SUCH_LOUNGE in response.text
    assert guest_names_in(app, code) == []


def test_expired_lounge_cannot_be_joined(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    expire(app, code)
    sign_in("kai-lee")

    response = join(client, code)

    assert response.status_code == 400
    assert NO_SUCH_LOUNGE in response.text


def test_joining_does_not_keep_a_lounge_open(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    before = stored_lounge(app, code)["delete_after"]
    sign_in("kai-lee")

    join(client, code)

    assert stored_lounge(app, code)["delete_after"] == before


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


def test_the_screen_asks_every_two_seconds_and_says_what_it_shows(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    page = client.get(f"/lounges/{code}").text

    assert f'hx-get="/lounges/{code}/view" hx-trigger="every 2s"' in page
    assert 'hx-vals=\'{"version": "1"}\'' in page


def test_an_unchanged_lounge_is_not_sent_again(client, lounge_with_two_guests):
    code = lounge_with_two_guests
    seen = version_on(client.get(f"/lounges/{code}").text)

    unchanged = client.get(f"/lounges/{code}/view", query_string={"version": seen})
    advance(client, code, "lobby", 1)
    changed = client.get(f"/lounges/{code}/view", query_string={"version": seen})

    assert unchanged.status_code == 204
    assert unchanged.text == ""
    assert changed.status_code == 200
    assert "Text 1 of 2" in changed.text


def test_every_change_a_player_sees_raises_the_version(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    versions = [stored_lounge(app, code)["version"]]

    advance(client, code, "lobby", 1)
    versions.append(stored_lounge(app, code)["version"])
    sign_in("kai-lee")
    guess(client, code, "ai")
    versions.append(stored_lounge(app, code)["version"])

    assert versions == [3, 4, 5]


def test_a_guess_shows_on_every_screen_without_the_guess(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    seen = version_on(client.get(f"/lounges/{code}").text)
    sign_in("lena-park")
    guess(client, code, "ai")
    sign_in("kai-lee")

    response = client.get(f"/lounges/{code}/view", query_string={"version": seen})

    assert response.status_code == 200
    assert card("lena-park", 0, "Guessed") in response.text
    assert card("kai-lee", 0, "Waiting") in response.text


def test_a_poll_reads_only_the_text_on_screen(
    client, sign_in, lounge_with_two_guests, monkeypatch
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    text_bodies_read = []
    real_find_one = mongomock.Collection.find_one

    def find_one_and_count_texts(collection, *args, **kwargs):
        found = real_find_one(collection, *args, **kwargs)
        texts = (found or {}).get("texts", [])
        text_bodies_read.append(sum(1 for text in texts if "text" in text))
        return found

    monkeypatch.setattr(mongomock.Collection, "find_one", find_one_and_count_texts)
    sign_in("kai-lee")

    response = client.get(f"/lounges/{code}/view")

    assert "Normalization reduces redundancy." in response.text
    assert max(text_bodies_read) == 1


def test_view_tells_htmx_to_stop_once_the_lounge_is_finished(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    assert client.get(f"/lounges/{code}/view").status_code == 200
    set_lounge(app, code, phase="finished")

    response = client.get(f"/lounges/{code}/view", query_string={"version": "1"})

    assert response.status_code == 286
    assert "hx-trigger" not in response.text
    assert "final places" in response.text


def test_no_answer_or_guess_is_in_the_page_before_the_reveal(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client, [{"text": "Certainly, here it is.", "is_ai": True}])
    for guest_name in ("kai-lee", "lena-park"):
        sign_in(guest_name)
        join(client, code)
    lobby = client.get(f"/lounges/{code}/view").text
    sign_in("mei-chen")
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    guess(client, code, "ai")

    pages = [lobby]
    for viewer in ("kai-lee", "lena-park", "mei-chen"):
        sign_in(viewer)
        pages.append(client.get(f"/lounges/{code}/view").text)

    for page in pages:
        assert "Written by" not in page
        assert "<strong>AI</strong>" not in page
        assert ", right" not in page
        assert ", wrong" not in page
    for page in pages[1:]:
        assert card("kai-lee", 0, "Guessed") in page
    assert "You picked: AI" in pages[1]
    assert "You picked" not in pages[2]
    assert "Certainly, here it is." not in lobby


def test_the_buttons_stay_still_while_the_screen_refreshes(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    lobby = client.get(f"/lounges/{code}").text
    advance(client, code, "lobby", 1)
    host_guessing = client.get(f"/lounges/{code}").text
    sign_in("kai-lee")
    guest_guessing = client.get(f"/lounges/{code}").text

    assert '<form id="step-lobby-1" hx-preserve="true"' in lobby
    assert '<form id="step-guessing-1" hx-preserve="true"' in host_guessing
    assert '<form id="close-lounge" hx-preserve="true"' in host_guessing
    assert '<form id="guess-1" hx-preserve="true"' in guest_guessing
