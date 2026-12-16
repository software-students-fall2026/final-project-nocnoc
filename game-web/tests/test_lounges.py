"""Tests for opening, joining, finding and polling peer review lounges."""

from datetime import timedelta

import mongomock
import pytest
from werkzeug.exceptions import ServiceUnavailable

from app.lounges import (
    LOUNGE_ALREADY_OPEN,
    LOUNGE_CLOSED,
    LOUNGE_FULL,
    build_view,
    NO_SUCH_LOUNGE,
    NO_SUCH_PACK,
    create_lounge,
    explain_failed_join,
    find_lounge,
    make_codes,
    read_text,
)
from tests.lounge_helpers import (
    PACK,
    lounges_in_database,
    packs_in_database,
    stored_lounge,
    time_left,
    set_lounge,
    expire,
    open_lounge,
    open_lounge_with,
    save_pack,
    shown_on,
    join,
    advance,
    guess,
    add_guests,
    guest_names_in,
    card,
    TEXTS,
)

# Opening a Lounge from a pack (#39, #69)


def test_host_opens_a_lounge_from_a_pack_and_gets_an_eight_digit_code(
    app, client, sign_in
):
    sign_in("mei-chen")

    code = open_lounge(client)

    lounge = stored_lounge(app, code)
    assert lounge["host_username"] == "mei-chen"
    assert (lounge["pack_name"], lounge["pace"]) == ("Database essays", "normal")
    assert lounge["phase"] == "lobby"
    assert lounge["texts"] == TEXTS
    assert lounge["players"] == []
    assert lounge["version"] == 1
    page = client.get(f"/lounges/{code}").text
    assert f'<p class="led" data-color="green">{code[:4]} {code[4:]}</p>' in page


@pytest.mark.parametrize("pack_id", ["", "not-an-id", "0" * 24])
def test_a_lounge_needs_a_pack_that_is_there(app, client, sign_in, pack_id):
    sign_in("mei-chen")

    response = client.post("/lounges", data={"pack": pack_id})

    assert response.status_code == 400
    assert NO_SUCH_PACK in response.text
    assert lounges_in_database(app).count_documents({}) == 0


def test_a_lounge_keeps_its_texts_when_its_pack_is_deleted(app, client, sign_in):
    sign_in("mei-chen")
    pack_id = save_pack(client)
    code = open_lounge_with(client, pack_id)

    client.post(f"/packs/{pack_id}/delete")
    add_guests(app, code, 1)
    advance(client, code, "lobby", 1)

    assert packs_in_database(app).count_documents({}) == 0
    assert "Normalization reduces redundancy." in client.get(f"/lounges/{code}").text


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


def test_two_lounges_get_different_codes(app):
    with app.app_context():
        codes = {create_lounge(f"host-{i}", PACK, make_codes()) for i in range(20)}

    assert len(codes) == 20


def test_a_code_in_use_is_skipped_for_the_next_one(app):
    with app.app_context():
        create_lounge("mei-chen", PACK, ["11111111"])

        code = create_lounge("kai-lee", PACK, ["11111111", "22222222"])

    assert code == "22222222"
    assert stored_lounge(app, "22222222")["host_username"] == "kai-lee"
    assert stored_lounge(app, "11111111")["host_username"] == "mei-chen"


def test_when_every_code_is_in_use_the_host_is_asked_to_try_again(app):
    with app.app_context():
        create_lounge("mei-chen", PACK, ["11111111"])

        with pytest.raises(ServiceUnavailable):
            create_lounge("kai-lee", PACK, ["11111111", "11111111", "11111111"])


def test_a_host_closes_their_lounge_before_hosting_another(app, client, sign_in):
    sign_in("mei-chen")
    pack_id = save_pack(client)
    first = open_lounge_with(client, pack_id)

    response = client.post("/lounges", data={"pack": pack_id})

    assert response.status_code == 400
    assert LOUNGE_ALREADY_OPEN in response.text
    assert "disabled>Host</button>" in response.text
    assert lounges_in_database(app).count_documents({}) == 1
    with app.app_context():
        assert find_lounge(first) is not None


def test_a_host_can_host_again_while_guests_read_the_last_scores(app, client, sign_in):
    sign_in("mei-chen")
    pack_id = save_pack(client)
    first = open_lounge_with(client, pack_id)
    set_lounge(app, first, phase="finished")

    second = open_lounge_with(client, pack_id)

    with app.app_context():
        assert find_lounge(first)["phase"] == "finished"
        assert find_lounge(second) is not None


def test_a_second_lounge_from_a_double_click_closes_the_first(app):
    """Two Host clicks at once both pass the check, and the newer Lounge wins."""
    with app.app_context():
        create_lounge("kai-lee", PACK, ["33333333"])
        create_lounge("mei-chen", PACK, ["11111111"])

        create_lounge("mei-chen", PACK, ["22222222"])

        assert find_lounge("11111111") is None
        assert find_lounge("22222222") is not None
        assert find_lounge("33333333") is not None


def test_a_text_with_markup_is_shown_as_plain_text(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client, [{"text": "<script>alert(1)</script>", "answer": "ai"}])
    add_guests(app, code, 1)

    advance(client, code, "lobby", 1)

    page = client.get(f"/lounges/{code}").text
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_peer_review_shows_the_lounge_the_host_is_in(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    page = client.get("/lounges").text

    assert '<span class="title-text">Your Lounge</span>' in page
    assert f"<p><b>{code[:4]} {code[4:]}</b> &middot; Database essays</p>" in page
    assert (
        f'<a class="button" href="/lounges/{code}" data-default="true">Go back</a>'
        in page
    )
    assert "Close it to host another." in page
    assert "disabled>Host</button>" in page


def test_a_player_who_hosts_one_and_sits_in_another_goes_back_to_theirs(
    client, sign_in
):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("kai-lee")
    join(client, code)
    open_lounge(client)

    page = client.get("/lounges").text

    assert (
        f'<a class="button" href="/lounges/{code}" data-default="true">Go back</a>'
        not in page
    )
    assert "Close it to host another." in page


def test_a_guest_sees_the_lounge_they_sit_in(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("kai-lee")
    join(client, code)
    save_pack(client)

    page = client.get("/lounges").text

    assert (
        f'<a class="button" href="/lounges/{code}" data-default="true">Go back</a>'
        in page
    )
    assert "Close it to host another." not in page
    assert '<button type="submit" data-default="true">Host</button>' in page


def test_a_finished_lounge_is_not_shown_to_go_back_to(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    set_lounge(app, code, phase="finished")

    assert "Your Lounge" not in client.get("/lounges").text


def test_a_lounge_reads_its_members_through_an_index(app, client, sign_in):
    sign_in("mei-chen")
    open_lounge(client)

    indexes = lounges_in_database(app).index_information()

    assert "host_username_1" in indexes
    assert "players.username_1" in indexes


def test_home_page_links_to_peer_review(client, sign_in):
    sign_in("mei-chen")

    assert '<a class="button menu-item" href="/lounges">' in client.get("/").text


def test_the_faculty_lounge_has_the_join_and_pack_forms(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/lounges").text

    assert 'action="/packs/upload" enctype="multipart/form-data"' in page
    assert 'type="file" name="pack"' in page
    assert '<a class="button" href="/packs/new">' in page
    assert 'name="code" value="" inputmode="numeric"' in page


def test_expired_lounge_is_gone_before_mongodb_deletes_it(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    expire(app, code)

    assert client.get(f"/lounges/{code}").status_code == 404


# Joining and polling (#40)


@pytest.mark.parametrize("between", [" ", "-", ""])
def test_guest_joins_with_the_code_however_it_is_split(app, client, sign_in, between):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("kai-lee")

    response = join(client, f" {code[:4]}{between}{code[4:]} ")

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
        create_lounge("mei-chen", PACK, ["abcd1234"])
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


def test_a_stranger_with_the_link_is_asked_to_join_and_sees_only_the_pack(
    client, sign_in
):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("stranger")

    page = client.get(f"/lounges/{code}")
    view = client.get(f"/lounges/{code}/view")

    assert page.status_code == 200
    assert f"<p>Join Lounge {code[:4]} {code[4:]}?</p>" in page.text
    assert "Database essays. 2 texts. Normal." in page.text
    assert (
        '<form class="row" data-align="end" method="post" action="/lounges/join">'
        in page.text
    )
    assert f'<input type="hidden" name="code" value="{code}">' in page.text
    assert TEXTS[0]["text"] not in page.text
    assert view.status_code == 286
    assert "Lounge closed." in view.text
    assert code not in view.text


def test_polling_stops_when_the_lounge_is_gone(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    lounges_in_database(app).delete_one({"code": code})

    response = client.get(f"/lounges/{code}/view")

    assert response.status_code == 286
    assert "hx-trigger" not in response.text
    assert "Lounge closed." in response.text


def test_the_screen_asks_every_two_seconds_and_says_what_it_shows(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    page = client.get(f"/lounges/{code}").text

    assert f'hx-get="/lounges/{code}/view" hx-trigger="every 2s"' in page
    assert 'hx-vals=\'{"version": "1", "page": "lobby"}\'' in page


def test_an_unchanged_lounge_is_not_sent_again(client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    seen = shown_on(client.get(f"/lounges/{code}").text)

    unchanged = client.get(f"/lounges/{code}/view", query_string=seen)
    sign_in("ana")
    join(client, code)
    sign_in("mei-chen")
    changed = client.get(f"/lounges/{code}/view", query_string=seen)

    assert unchanged.status_code == 204
    assert unchanged.text == ""
    assert "HX-Refresh" not in unchanged.headers
    assert changed.status_code == 200
    assert card("ana", 0, "") in changed.text


def test_a_new_text_loads_the_whole_page_again(client, lounge_with_two_guests):
    """The page holds the text, which a poll never sends, so the page reloads."""
    code = lounge_with_two_guests
    seen = shown_on(client.get(f"/lounges/{code}").text)

    advance(client, code, "lobby", 1)
    response = client.get(f"/lounges/{code}/view", query_string=seen)

    assert response.status_code == 204
    assert response.headers["HX-Refresh"] == "true"
    assert shown_on(client.get(f"/lounges/{code}").text)["page"] == "1"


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
    seen = shown_on(client.get(f"/lounges/{code}").text)
    sign_in("lena-park")
    guess(client, code, "ai")
    sign_in("kai-lee")

    response = client.get(f"/lounges/{code}/view", query_string=seen)

    assert response.status_code == 200
    assert "Normalization reduces redundancy." not in response.text
    assert card("lena-park", 0, "Guessed") in response.text
    assert card("kai-lee", 0, "Waiting") in response.text


def test_a_poll_reads_no_text_and_a_page_reads_only_the_one_on_screen(
    client, sign_in, lounge_with_two_guests, monkeypatch
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    seen = {"version": "1", "page": "1"}
    text_bodies_read = []
    real_find_one = mongomock.Collection.find_one

    def find_one_and_count_texts(collection, *args, **kwargs):
        found = real_find_one(collection, *args, **kwargs)
        texts = (found or {}).get("texts", [])
        text_bodies_read.append(sum(1 for text in texts if "text" in text))
        return found

    monkeypatch.setattr(mongomock.Collection, "find_one", find_one_and_count_texts)
    sign_in("kai-lee")

    poll = client.get(f"/lounges/{code}/view", query_string=seen)
    bodies_in_poll = max(text_bodies_read)
    page = client.get(f"/lounges/{code}")

    assert poll.status_code == 200
    assert bodies_in_poll == 0
    assert "Normalization reduces redundancy." in page.text
    assert max(text_bodies_read) == 1


def test_view_tells_htmx_to_stop_once_the_lounge_is_finished(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    seen = shown_on(client.get(f"/lounges/{code}").text)
    assert client.get(f"/lounges/{code}/view", query_string=seen).status_code == 204
    set_lounge(app, code, phase="finished")

    response = client.get(f"/lounges/{code}/view", query_string={"version": "1"})

    assert response.status_code == 286
    assert response.headers["HX-Refresh"] == "true"
    assert "hx-trigger" not in client.get(f"/lounges/{code}").text


def test_no_answer_or_guess_is_in_the_page_before_the_reveal(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client, [{"text": "Certainly, here it is.", "answer": "ai"}])
    for guest_name in ("kai-lee", "lena-park"):
        sign_in(guest_name)
        join(client, code)
    lobby = client.get(f"/lounges/{code}").text
    sign_in("mei-chen")
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    guess(client, code, "ai")

    pages = [lobby]
    for viewer in ("kai-lee", "lena-park", "mei-chen"):
        sign_in(viewer)
        pages.append(client.get(f"/lounges/{code}").text)
        seen = {"version": "0", "page": "1"}
        pages.append(client.get(f"/lounges/{code}/view", query_string=seen).text)

    for page in pages:
        assert 'class="verdict"' not in page
        assert "<strong>AI</strong>" not in page
        assert "verdict" not in page
        assert ", right" not in page
        assert ", wrong" not in page
    for page in pages[1:]:
        assert card("kai-lee", 0, "Guessed") in page
    assert "Your pick: AI" in pages[1]
    assert 'data-answer="ai" aria-pressed="true"' in pages[1]
    assert "Your pick" not in pages[3]
    for page in [lobby, *pages[3:]]:
        assert 'aria-pressed="true"' not in page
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
    assert '<form id="guess-1-none" hx-preserve="true"' in guest_guessing


@pytest.mark.parametrize("phase", ["lobby", "guessing", "finished"])
def test_the_answer_is_not_handed_to_the_page_before_the_reveal(
    app, client, sign_in, phase
):
    sign_in("mei-chen")
    code = open_lounge(client)
    add_guests(app, code, 1)
    advance(client, code, "lobby", 1)
    set_lounge(app, code, phase=phase)

    with app.app_context():
        view = build_view(find_lounge(code), "mei-chen")

    assert "answer" not in view


def test_the_lobby_says_one_text_for_a_pack_of_one(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client, [{"text": "Only one.", "answer": "ai"}])

    page = client.get(f"/lounges/{code}").text

    assert "1 text. Normal." in page
    assert "1 texts" not in page


def test_a_text_read_brings_back_only_that_text(app, client, sign_in, monkeypatch):
    sign_in("mei-chen")
    code = open_lounge(client)
    projections = []
    real_find_one = type(lounges_in_database(app)).find_one

    def find_one_and_keep_projection(collection, *args, **kwargs):
        projections.append(args[1] if len(args) > 1 else None)
        return real_find_one(collection, *args, **kwargs)

    monkeypatch.setattr(
        type(lounges_in_database(app)), "find_one", find_one_and_keep_projection
    )

    with app.app_context():
        assert read_text(code, 2) == TEXTS[1]["text"]

    assert projections[-1] == {"_id": 0, "code": 1, "texts": {"$slice": [1, 1]}}


# Races found in the audit (#71)


def test_joining_a_lounge_that_just_closed_says_it_is_gone(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    expire(app, code)

    with app.app_context():
        assert explain_failed_join(code, "kai-lee") == NO_SUCH_LOUNGE


def test_joining_a_lounge_that_just_finished_says_it_is_gone(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    set_lounge(app, code, phase="finished")

    with app.app_context():
        assert explain_failed_join(code, "kai-lee") == NO_SUCH_LOUNGE


def test_a_lounge_deleted_between_two_reads_says_it_has_closed(
    app, client, sign_in, monkeypatch
):
    """The page reads the Lounge, then its text. The Lounge goes in between."""
    sign_in("mei-chen")
    code = open_lounge(client)
    add_guests(app, code, 1)
    advance(client, code, "lobby", 1)
    real_read_text = read_text

    def close_then_read(*args):
        lounges_in_database(app).delete_one({"code": code})
        return real_read_text(*args)

    monkeypatch.setattr("app.lounges.read_text", close_then_read)

    response = client.get(f"/lounges/{code}")

    assert response.status_code == 404
    assert LOUNGE_CLOSED in response.text


def test_a_closed_lounge_says_so_when_its_page_loads(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    expire(app, code)

    response = client.get(f"/lounges/{code}")

    assert response.status_code == 404
    assert LOUNGE_CLOSED in response.text
