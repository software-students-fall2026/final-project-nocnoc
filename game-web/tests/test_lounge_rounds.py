"""Tests for playing a lounge: steps, guesses, the reveal, time and scores."""

import re
from datetime import timedelta

import pytest

from app.lounges import (
    advance_lounge,
    count_guessing_seconds,
    find_lounge,
    give_more_time,
    keep_host_present,
    leave_little_time,
    reveal,
)
from tests.lounge_helpers import (
    shown_on,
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
    play_both_texts,
    add_guests,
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

    assert '<p class="verdict" data-answer="ai">AI</p>' in page
    assert card("kai-lee", 2, "AI, right") in page
    assert card("lena-park", 0, "No pick") in page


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
    code = open_lounge(client, [{"text": "Hello.", "answer": "human"}])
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
    assert (
        '<span class="title-text">Guess</span>'
        not in client.get(f"/lounges/{code}").text
    )


def test_a_guess_must_be_one_of_the_answers(
    app, client, sign_in, lounge_with_two_guests
):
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
    assert "Your pick: Human" in client.get(f"/lounges/{code}").text


def test_the_host_is_told_to_press_start(client, lounge_with_two_guests):
    page = client.get(f"/lounges/{lounge_with_two_guests}").text

    assert "Start when everyone is in." in page
    assert "Waiting for the host" not in page


def test_the_host_closes_the_lounge(client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests

    response = client.post(f"/lounges/{code}/close")

    assert response.headers["Location"] == "/lounges"
    sign_in("kai-lee")
    assert client.get(f"/lounges/{code}").status_code == 404
    poll = client.get(f"/lounges/{code}/view")
    assert poll.status_code == 286
    assert "Lounge closed." in poll.text


def test_the_x_asks_the_host_before_closing_for_everyone(
    client, lounge_with_two_guests
):
    code = lounge_with_two_guests
    shown = f"{code[:4]} {code[4:]}"

    lobby = client.get(f"/lounges/{code}").text
    question = client.get(f"/lounges/{code}/leave").text

    assert f'href="/lounges/{code}/leave" aria-label="Close"' in lobby
    assert "close-lounge" not in lobby
    assert f"<p>Close Lounge {shown} for everyone?</p>" in question
    assert f'method="post" action="/lounges/{code}/close">' in question
    assert '<button type="submit" data-default="true">Close</button>' in question
    assert f'<a class="button" href="/lounges/{code}">Back</a>' in question


def test_the_x_asks_a_guest_before_leaving(client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    sign_in("kai-lee")

    lobby = client.get(f"/lounges/{code}").text
    question = client.get(f"/lounges/{code}/leave").text

    assert f'href="/lounges/{code}/leave" aria-label="Leave"' in lobby
    assert f"<p>Leave Lounge {code[:4]} {code[4:]}?</p>" in question
    assert "You lose your seat and score." in question
    assert f'method="post" action="/lounges/{code}/leave">' in question


def test_a_guest_leaves_and_gives_up_their_seat(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    version = stored_lounge(app, code)["version"]
    sign_in("kai-lee")

    response = client.post(f"/lounges/{code}/leave")

    assert response.headers["Location"] == "/lounges"
    assert [guest["username"] for guest in stored_lounge(app, code)["players"]] == [
        "lena-park"
    ]
    assert stored_lounge(app, code)["version"] == version + 1
    assert "Join Lounge" in client.get(f"/lounges/{code}").text


def test_the_answer_shows_once_the_last_guest_who_has_not_picked_leaves(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    guess(client, code, "human")
    sign_in("lena-park")

    client.post(f"/lounges/{code}/leave")

    assert stored_lounge(app, code)["phase"] == "revealed"


def test_the_host_cannot_leave_without_closing(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests

    assert client.post(f"/lounges/{code}/leave").status_code == 403
    assert len(stored_lounge(app, code)["players"]) == 2


def test_no_one_leaves_a_finished_lounge(app, client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    set_lounge(app, code, phase="finished")
    sign_in("kai-lee")

    client.post(f"/lounges/{code}/leave")

    assert len(stored_lounge(app, code)["players"]) == 2


def test_start_waits_until_a_guest_is_in(app, client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    empty = client.get(f"/lounges/{code}").text
    advance(client, code, "lobby", 1)

    assert stored_lounge(app, code)["phase"] == "lobby"
    assert '<form id="step-lobby-1-waiting" hx-preserve="true"' in empty
    assert '<button type="submit" data-default="true" disabled>Start</button>' in empty
    sign_in("kai-lee")
    join(client, code)
    sign_in("mei-chen")
    assert "disabled>Start" not in client.get(f"/lounges/{code}").text


def test_the_rules_say_what_mixed_means_and_that_a_pick_can_change(
    client, lounge_with_two_guests
):
    lobby = client.get(f"/lounges/{lounge_with_two_guests}").text

    assert "<li>Pick Human, Mixed or AI. Mixed is a person and AI.</li>" in lobby
    assert "<li>Change your pick until the answer shows.</li>" in lobby
    assert "<li>The answer shows when time is up or everyone has picked.</li>" in lobby


def test_a_pick_redraws_only_the_part_that_changes(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    before = client.get(f"/lounges/{code}").text
    guess(client, code, "mixed")
    after = client.get(f"/lounges/{code}").text

    action = f"/lounges/{code}/guess"
    assert (
        f'hx-post="{action}" hx-target="#lounge-view" hx-select="#lounge-view"'
        in before
    )
    assert 'hx-sync="#lounge-view:replace"' in before
    assert '<form id="guess-1-none" hx-preserve="true"' in before
    assert '<form id="guess-1-mixed" hx-preserve="true"' in after


HTMX = {"HX-Request": "true"}


def htmx_guess(client, code, choice, text_number):
    """Guess as the page's htmx does, and return the final response."""
    data = {"guess": choice, "text_number": text_number}
    return client.post(
        f"/lounges/{code}/guess", data=data, headers=HTMX, follow_redirects=True
    )


def test_a_pick_while_the_text_is_up_answers_with_the_view(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    response = htmx_guess(client, code, "mixed", 1)

    assert response.status_code == 200
    assert response.text.lstrip().startswith('<div id="lounge-view"')
    assert "<p>Your pick: Mixed</p>" in response.text
    assert guess(client, code, "ai").headers["Location"] == f"/lounges/{code}"


def test_a_pick_after_the_host_moved_on_loads_the_new_text(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    advance(client, code, "guessing", 1)
    advance(client, code, "revealed", 1)
    sign_in("kai-lee")

    response = htmx_guess(client, code, "human", 1)

    assert response.status_code == 204
    assert response.headers["HX-Refresh"] == "true"
    assert stored_lounge(app, code)["players"][0]["guesses"] == {}


def test_a_pick_after_the_last_text_loads_the_scores(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)
    advance(client, code, "revealed", 2)
    sign_in("lena-park")

    response = htmx_guess(client, code, "human", 2)

    assert response.status_code == 286
    assert response.headers["HX-Refresh"] == "true"


def test_start_does_nothing_if_the_last_guest_left_after_it_was_read(
    app, lounge_with_two_guests
):
    code = lounge_with_two_guests
    with app.app_context():
        read_before_they_left = find_lounge(code)
        set_lounge(app, code, players=[])
        advance_lounge(read_before_they_left)

    assert stored_lounge(app, code)["phase"] == "lobby"


def test_a_stranger_can_neither_ask_to_leave_nor_leave(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    sign_in("gus-moreno")

    assert client.get(f"/lounges/{code}/leave").status_code == 404
    assert client.post(f"/lounges/{code}/leave").status_code == 404
    assert len(stored_lounge(app, code)["players"]) == 2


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
        advance_lounge(lounge)

    assert stored_lounge(app, code)["phase"] == "guessing"
    assert time_left(app, code) < timedelta(0)


# The countdown and the reveal by itself (#61)


def run_out_the_clock(app, code):
    """Move the end of guessing a second into the past."""
    set_lounge(app, code, guessing_ends_at=utc_now() - timedelta(seconds=1))


def seconds_given(app, code):
    """Return how many seconds the current text was given for guessing."""
    lounge = stored_lounge(app, code)
    time_given = lounge["guessing_ends_at"] - lounge["guessing_started_at"]

    return round(time_given.total_seconds())


@pytest.mark.parametrize(
    "pace, letter_count, seconds",
    [
        ("quick", 1, 6),
        ("quick", 100, 9),
        ("normal", 20, 11),
        ("normal", 21, 12),
        ("normal", 1000, 60),
        ("slow", 100, 24),
        ("slow", 5000, 300),
    ],
)
def test_a_longer_text_gets_more_time_at_the_packs_pace(pace, letter_count, seconds):
    assert count_guessing_seconds(pace, letter_count) == seconds


def test_start_and_next_give_each_text_the_time_for_its_length(app, client, sign_in):
    sign_in("mei-chen")
    texts = [{"text": "a" * 100, "answer": "ai"}, {"text": "b" * 1000, "answer": "ai"}]
    code = open_lounge(client, texts, pace="slow")
    sign_in("kai-lee")
    join(client, code)
    sign_in("mei-chen")
    advance(client, code, "lobby", 1)
    first = seconds_given(app, code)
    advance(client, code, "guessing", 1)
    advance(client, code, "revealed", 1)

    second = seconds_given(app, code)

    assert (first, second) == (24, 99)
    sign_in("kai-lee")
    page = client.get(f"/lounges/{code}").text
    # Rounded up, so it reads 99 unless the request took over a second.
    assert re.search(r'data-seconds-left="(98|99)">', page)
    assert re.search(r'data-clock-face="true">1:(38|39)</span>', page)
    assert '<progress max="99" value="' in page


def test_the_answer_is_revealed_when_the_time_is_up(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")
    seen = shown_on(client.get(f"/lounges/{code}").text)
    run_out_the_clock(app, code)

    response = client.get(f"/lounges/{code}/view", query_string=seen)

    assert stored_lounge(app, code)["phase"] == "revealed"
    assert response.status_code == 200
    assert '<p class="verdict" data-answer="human">Human</p>' in response.text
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

    assert '<p class="verdict" data-answer="human">Human</p>' in page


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


def test_a_guess_after_the_time_is_up_counts_for_nothing(
    app, client, sign_in, lounge_with_two_guests
):
    """No screen has revealed the answer yet, but the time is already up."""
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    run_out_the_clock(app, code)
    sign_in("kai-lee")

    guess(client, code, "human", text_number=1)

    assert stored_lounge(app, code)["players"][0]["guesses"] == {}


# Mixed answers, and the host's time buttons (#70)


def test_a_mixed_text_scores_only_a_mixed_guess(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client, [{"text": "Half and half.", "answer": "mixed"}])
    for guest_name, choice in (("ana", "mixed"), ("ben", "human"), ("cy", "ai")):
        sign_in(guest_name)
        join(client, code)
    sign_in("mei-chen")
    advance(client, code, "lobby", 1)
    for guest_name, choice in (("ana", "mixed"), ("ben", "human"), ("cy", "ai")):
        sign_in(guest_name)
        guess(client, code, choice)

    page = client.get(f"/lounges/{code}").text

    assert 'class="verdict" data-answer="mixed">Mixed</p>' in page
    assert card("ana", 1, "Mixed, right") in page
    assert card("ben", 0, "Human, wrong") in page
    assert card("cy", 0, "AI, wrong") in page


def test_a_guest_sees_three_stamps(client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    sign_in("kai-lee")

    page = client.get(f"/lounges/{code}").text

    for answer in ("human", "mixed", "ai"):
        assert f'name="guess" value="{answer}" data-answer="{answer}"' in page


def change_time(client, code, change, text_number=1):
    """Press the host's more or less time button for this text."""
    data = {"change": change, "text_number": text_number}

    return client.post(f"/lounges/{code}/time", data=data)


def seconds_left(app, code):
    """Return the seconds left for guessing the current text."""
    left = stored_lounge(app, code)["guessing_ends_at"] - utc_now()

    return left.total_seconds()


def test_more_time_adds_ten_seconds_for_everyone(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    before = stored_lounge(app, code)

    response = change_time(client, code, "more")

    after = stored_lounge(app, code)
    assert response.headers["Location"] == f"/lounges/{code}"
    added = after["guessing_ends_at"] - before["guessing_ends_at"]
    assert abs(added - timedelta(seconds=10)) < timedelta(milliseconds=5)
    assert after["version"] == before["version"] + 1


def test_less_time_leaves_everyone_ten_seconds(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    set_lounge(app, code, guessing_ends_at=utc_now() + timedelta(seconds=40))

    change_time(client, code, "less")

    assert 9 < seconds_left(app, code) <= 10


def test_less_time_never_makes_the_time_longer(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    soon = utc_now() + timedelta(seconds=4)
    set_lounge(app, code, guessing_ends_at=soon)
    version = stored_lounge(app, code)["version"]

    change_time(client, code, "less")

    assert seconds_left(app, code) < 5
    assert stored_lounge(app, code)["version"] == version


def test_more_time_never_goes_past_five_minutes(app, client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    set_lounge(app, code, guessing_ends_at=utc_now() + timedelta(seconds=295))

    change_time(client, code, "more")

    assert 299 < seconds_left(app, code) <= 300


@pytest.mark.parametrize("change", [give_more_time, leave_little_time])
def test_two_clicks_at_once_change_the_time_once(
    app, client, lounge_with_two_guests, change
):
    """Both clicks read the Lounge before either one changed it."""
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    set_lounge(app, code, guessing_ends_at=utc_now() + timedelta(seconds=60))
    with app.app_context():
        lounge = find_lounge(code)
        change(lounge)
        after_one_click = stored_lounge(app, code)
        change(lounge)

    assert stored_lounge(app, code) == after_one_click


@pytest.mark.parametrize("phase", ["lobby", "revealed"])
def test_the_time_changes_only_while_a_text_is_up(
    app, client, lounge_with_two_guests, phase
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    set_lounge(app, code, phase=phase)
    before = stored_lounge(app, code)

    change_time(client, code, "more")

    assert stored_lounge(app, code) == before


def test_more_time_cannot_bring_back_a_text_whose_time_is_up(
    app, client, lounge_with_two_guests
):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    run_out_the_clock(app, code)
    before = stored_lounge(app, code)

    change_time(client, code, "more")

    assert stored_lounge(app, code) == before


def test_a_time_click_from_an_old_text_does_nothing(
    app, client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)
    before = stored_lounge(app, code)

    change_time(client, code, "more", text_number=1)

    assert stored_lounge(app, code) == before


def test_only_the_host_changes_the_time(app, client, sign_in, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)
    before = stored_lounge(app, code)
    sign_in("kai-lee")

    response = change_time(client, code, "more")

    assert response.status_code == 403
    assert stored_lounge(app, code) == before


@pytest.mark.parametrize(
    "data",
    [{"change": "lots", "text_number": 1}, {"change": "more", "text_number": "x"}, {}],
    ids=["unknown_change", "not_a_number", "missing"],
)
def test_a_time_change_that_makes_no_sense_is_refused(
    client, lounge_with_two_guests, data
):
    code = lounge_with_two_guests

    assert client.post(f"/lounges/{code}/time", data=data).status_code == 400


def test_the_host_sees_the_time_buttons(client, lounge_with_two_guests):
    code = lounge_with_two_guests
    advance(client, code, "lobby", 1)

    page = client.get(f"/lounges/{code}").text

    assert '<form id="time-more-1" hx-preserve="true"' in page
    assert '<form id="time-less-1" hx-preserve="true"' in page


def test_the_final_screen_lists_each_text_and_how_many_got_it(
    client, sign_in, lounge_with_two_guests
):
    code = lounge_with_two_guests
    play_both_texts(client, sign_in, code)

    advance(client, code, "revealed", 2)

    page = client.get(f"/lounges/{code}").text
    assert '<b class="stamp-word" data-answer="human">Human</b>' in page
    assert '<span class="recap-start">Normalization reduces redundancy.</span>' in page
    assert '<b class="stamp-word" data-answer="ai">AI</b>' in page
    assert page.count("1 of 2 right") == 2


def test_the_recap_shortens_a_long_text_to_one_line(app, client, sign_in):
    sign_in("mei-chen")
    long_text = "word " * 30 + "\n\nend"
    code = open_lounge(client, [{"text": long_text, "answer": "human"}])
    add_guests(app, code, 1)
    advance(client, code, "lobby", 1)
    advance(client, code, "guessing", 1)

    advance(client, code, "revealed", 1)

    page = client.get(f"/lounges/{code}").text
    shortened = ("word " * 12).strip() + "..."
    assert f'<span class="recap-start">{shortened}</span>' in page
