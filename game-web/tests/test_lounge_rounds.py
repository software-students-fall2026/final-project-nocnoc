import re
from datetime import timedelta

import pytest

from app.lounges import (
    advance_lounge,
    find_lounge,
    keep_host_present,
    reveal,
)
from tests.lounge_helpers import (
    utc_now,
    stored_lounge,
    time_left,
    set_lounge,
    expire,
    open_lounge,
    lounge_guesses,
    join,
    advance,
    guess,
    card,
    version_on,
    play_both_texts,
)

# The host's controls, closing and the cards (#41, #61)


def test_host_starts_and_everyone_sees_the_first_text(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests

    advance(client, code, "lobby", 1)

    assert stored_lounge(app, code)["phase"] == "guessing"
    sign_in("kai-lee")
    page = client.get(f"/lounges/{code}").text
    assert "Normalization reduces redundancy." in page
    assert "Text 1 of 2" in page


@pytest.mark.parametrize("phase", ["lobby", "guessing"])
def test_a_guest_cannot_start_or_advance(
    app, client, sign_in, lounge_with_two_guests, phase
):
    code = lounge_with_two_guests
    set_lounge(app, code, phase=phase)
    sign_in("kai-lee")

    response = advance(client, code, phase, 1)

    assert response.status_code == 403
    assert stored_lounge(app, code)["phase"] == phase


def test_a_stranger_cannot_advance(app, client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    sign_in("stranger")

    assert advance(client, code, "lobby", 1).status_code == 404
    assert stored_lounge(app, code)["phase"] == "lobby"


def test_a_double_next_cannot_skip_a_reveal(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    advance(client, code, "lobby", 1)

    advance(client, code, "guessing", 1)
    advance(client, code, "guessing", 1)

    lounge = stored_lounge(app, code)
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


def test_the_reveal_turns_every_card_over(client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)

    page = client.get(f"/lounges/{code}").text

    assert "Written by: <strong>AI</strong>" in page
    assert card("kai-lee", 2, "AI, right") in page
    assert card("lena-park", 0, "No guess, wrong") in page


def test_finishing_ranks_the_guests(client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)

    advance(client, code, "revealed", 2)

    page = client.get(f"/lounges/{code}").text
    assert page.index("kai-lee") < page.index("lena-park")
    assert card("kai-lee", 2, "Place 1") in page
    assert card("lena-park", 0, "Place 2") in page


def test_guests_with_the_same_score_share_a_place(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client, [{"text": "Hello.", "is_ai": False}])
    for guest_name in ("ana", "ben", "cy"):
        sign_in(guest_name)
        join(client, code)
    sign_in("mei-chen")
    advance(client, code, "lobby", 1)
    for guest_name, choice in (("ana", "ai"), ("ben", "human"), ("cy", "human")):
        sign_in(guest_name)
        guess(client, code, choice)
    sign_in("mei-chen")
    advance(client, code, "guessing", 1)

    advance(client, code, "revealed", 1)

    page = client.get(f"/lounges/{code}").text
    assert card("ben", 1, "Place 1") in page
    assert card("cy", 1, "Place 1") in page
    assert card("ana", 0, "Place 3") in page


def test_finishing_adds_to_each_guests_lounge_guesses_once(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)

    advance(client, code, "revealed", 2)
    advance(client, code, "revealed", 2)

    assert stored_lounge(app, code)["phase"] == "finished"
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
    assert stored_lounge(app, code)["players"][0]["guesses"] == {}


def test_a_guess_from_a_screen_left_behind_counts_for_nothing(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    advance(client, code, "guessing", 1)
    advance(client, code, "revealed", 1)
    sign_in("kai-lee")

    guess(client, code, "ai", text_number=1)

    assert stored_lounge(app, code)["players"][0]["guesses"] == {}


@pytest.mark.parametrize("text_number", ["x", "9" * 5000, ""])
def test_a_guess_needs_a_text_number(
    app, client, sign_in, lounge_with_two_guests, text_number
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    response = guess(client, code, "ai", text_number=text_number)

    assert response.status_code == 400
    assert stored_lounge(app, code)["players"][0]["guesses"] == {}


@pytest.mark.parametrize("phase", ["lobby", "revealed"])
def test_a_guess_only_counts_while_guessing(
    app, client, sign_in, lounge_with_two_guests, phase
):
    code = lounge_with_two_guests
    set_lounge(app, code, phase=phase)
    sign_in("kai-lee")

    guess(client, code, "human", text_number=1)

    assert stored_lounge(app, code)["players"][0]["guesses"] == {}


def test_a_guest_can_change_their_mind_before_the_reveal(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    guess(client, code, "ai")
    guess(client, code, "human")

    assert stored_lounge(app, code)["players"][0]["guesses"] == {"1": "human"}
    assert "You picked: Human" in client.get(f"/lounges/{code}").text


def test_the_host_is_told_to_press_start(client, lounge_with_two_guests):
    page = client.get(f"/lounges/{lounge_with_two_guests}").text

    assert "Press Start when your guests are here. Guests here: 2 of 10." in page
    assert "Waiting for the host" not in page


def test_the_host_closes_the_lounge(client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests

    response = client.post(f"/lounges/{code}/close")

    assert response.headers["Location"] == "/lounges"
    sign_in("kai-lee")
    assert client.get(f"/lounges/{code}").status_code == 404
    poll = client.get(f"/lounges/{code}/view")
    assert poll.status_code == 286
    assert "This Lounge has closed." in poll.text


def test_a_guest_cannot_close_the_lounge(app, client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    sign_in("kai-lee")

    assert client.post(f"/lounges/{code}/close").status_code == 403
    with app.app_context():
        assert find_lounge(code) is not None


def test_a_lounge_closed_partway_adds_nothing_to_the_stats(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)

    client.post(f"/lounges/{code}/close")

    assert lounge_guesses(app, "kai-lee") == {"correct": 0, "total": 0}


# How long a Lounge stays open (#41)


def test_starting_gives_the_host_ten_minutes(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests

    advance(client, code, "lobby", 1)

    assert abs(time_left(app, code) - timedelta(minutes=10)) < timedelta(seconds=5)


def test_next_gives_the_host_ten_minutes(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    set_lounge(
        app, code, phase="guessing", delete_after=utc_now() + timedelta(minutes=2)
    )

    advance(client, code, "guessing", 1)

    assert abs(time_left(app, code) - timedelta(minutes=10)) < timedelta(seconds=5)


def test_a_finished_lounge_closes_after_five_minutes(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)

    advance(client, code, "revealed", 2)

    assert abs(time_left(app, code) - timedelta(minutes=5)) < timedelta(seconds=5)


def test_a_guess_does_not_keep_a_lounge_open(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    set_lounge(app, code, delete_after=utc_now() + timedelta(minutes=2))
    sign_in("kai-lee")

    guess(client, code, "ai")

    assert time_left(app, code) < timedelta(minutes=3)


def test_the_hosts_screen_keeps_a_lounge_open(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    set_lounge(app, code, delete_after=utc_now() + timedelta(minutes=2))

    client.get(f"/lounges/{code}/view")

    assert abs(time_left(app, code) - timedelta(minutes=10)) < timedelta(seconds=5)


def test_the_hosts_screen_writes_at_most_once_a_minute(
    app, client, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    recent = utc_now() + timedelta(minutes=9, seconds=30)
    set_lounge(app, code, delete_after=recent)

    client.get(f"/lounges/{code}/view")

    assert stored_lounge(app, code)["delete_after"] == recent.replace(
        microsecond=recent.microsecond // 1000 * 1000
    )


def test_a_guests_screen_does_not_keep_a_lounge_open(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    set_lounge(app, code, delete_after=utc_now() + timedelta(minutes=2))
    sign_in("kai-lee")

    client.get(f"/lounges/{code}/view")

    assert time_left(app, code) < timedelta(minutes=3)


def test_the_hosts_screen_does_not_keep_the_lobby_open(
    app, client, lounge_with_two_guests
):
    code = lounge_with_two_guests
    set_lounge(app, code, delete_after=utc_now() + timedelta(minutes=2))

    client.get(f"/lounges/{code}/view")

    assert time_left(app, code) < timedelta(minutes=3)


def test_nothing_reopens_a_lounge_that_just_closed(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    with app.app_context():
        lounge = find_lounge(code)
    expire(app, code)

    with app.app_context():
        keep_host_present(lounge, "mei-chen")
        advance_lounge(lounge, "guessing", 1)

    assert stored_lounge(app, code)["phase"] == "guessing"
    assert time_left(app, code) < timedelta(0)


# The countdown and the reveal by itself (#61)


def run_out_the_clock(app, code):
    set_lounge(app, code, guessing_ends_at=utc_now() - timedelta(seconds=1))


def test_start_and_next_give_each_text_thirty_seconds(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    first = stored_lounge(app, code)["guessing_ends_at"] - utc_now()
    advance(client, code, "guessing", 1)
    advance(client, code, "revealed", 1)

    second = stored_lounge(app, code)["guessing_ends_at"] - utc_now()

    for time_given in (first, second):
        assert abs(time_given - timedelta(seconds=30)) < timedelta(seconds=5)
    sign_in("kai-lee")
    page = client.get(f"/lounges/{code}").text
    # Rounded up, so it reads 30 unless the request took over a second.
    assert re.search(r'data-seconds-left="(29|30)">(29|30)</span>', page)


def test_the_answer_is_revealed_when_the_time_is_up(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    seen = version_on(client.get(f"/lounges/{code}").text)
    run_out_the_clock(app, code)

    response = client.get(f"/lounges/{code}/view", query_string={"version": seen})

    assert stored_lounge(app, code)["phase"] == "revealed"
    assert response.status_code == 200
    assert "Written by: <strong>Human</strong>" in response.text
    assert "data-seconds-left" not in response.text


def test_the_answer_waits_while_there_is_time_left(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    set_lounge(app, code, guessing_ends_at=utc_now() + timedelta(seconds=2))
    sign_in("kai-lee")

    client.get(f"/lounges/{code}/view")

    assert stored_lounge(app, code)["phase"] == "guessing"


def test_opening_the_page_after_the_time_is_up_shows_the_answer(
    app, client, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    run_out_the_clock(app, code)

    page = client.get(f"/lounges/{code}").text

    assert "Written by: <strong>Human</strong>" in page


def test_a_late_reveal_does_not_undo_a_later_step(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)
    advance(client, code, "revealed", 2)

    with app.app_context():
        reveal(code, 2)

    assert stored_lounge(app, code)["phase"] == "finished"


def test_the_time_running_out_reveals_once(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    run_out_the_clock(app, code)
    before = stored_lounge(app, code)["version"]

    client.get(f"/lounges/{code}")
    sign_in("kai-lee")
    client.get(f"/lounges/{code}/view")

    assert stored_lounge(app, code)["phase"] == "revealed"
    assert stored_lounge(app, code)["version"] == before + 1


def test_the_answer_is_revealed_once_every_guest_has_guessed(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    guess(client, code, "human")
    assert stored_lounge(app, code)["phase"] == "guessing"
    sign_in("lena-park")

    guess(client, code, "ai")

    assert stored_lounge(app, code)["phase"] == "revealed"
    assert card("lena-park", 0, "AI, wrong") in client.get(f"/lounges/{code}").text


def test_a_guest_who_joins_during_a_text_must_guess_it_too(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    guess(client, code, "human")
    sign_in("ana")
    join(client, code)
    sign_in("lena-park")

    guess(client, code, "ai")

    assert stored_lounge(app, code)["phase"] == "guessing"
