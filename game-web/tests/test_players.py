"""Tests for the profile, story reset, the campus map and the character."""

import re

import pytest

from app.players import CHARACTER_CHOICES
from tests.lounge_helpers import open_lounge
from tests.run_helpers import find_player, players_in_database, replace_run

AVATAR_IMAGE = re.compile(r'name="avatar" value="([^"]+)" required><img src="([^"]+)"')
PLACE = re.compile(
    r"""
    <a\ class="desktop-icon"\ href="([^"]+)">   # the link the place opens
    \s*<img[^>]*>\s*                            # its icon
    <span>([^<]+)                               # its name
    """,
    re.VERBOSE,
)
CHARACTER = {"name": "Professor Iwata", "avatar": "bow_tie", "title": "Lecturer"}
STORY_PLACES = ["Dean&#39;s office", "Your office", "Registrar"]

STATS = {
    "stories_finished": 4,
    "best_score": 240,
    "endings_reached": {"fired": 1, "tenured": 3},
    "students_saved": 5,
    "students_wrongly_referred": 7,
    "lounge_guesses": {"correct": 14, "total": 20},
}
A_RUN = {"seed": 8841203957, "run_id": "a1b2c3d4e5f60718", "stage": "memo", "day": 2}
A_RUN_PAGE = {"day": 2, "stage": "memo", "run": "a1b2c3d4e5f60718"}


def set_stats(app, username="mei-chen"):
    """Give a player the stats from the top of this file."""
    change = {"$set": {"stats": STATS}}
    players_in_database(app).update_one({"username": username}, change)


def test_the_profile_shows_the_six_stats(app, client, sign_in):
    sign_in("mei-chen")
    set_stats(app)

    page = client.get("/profile").text

    assert "Stories finished: 4" in page
    assert "Best score: 240" in page
    assert "<tr><td>Fired</td><td>1</td></tr>" in page
    assert "<tr><td>Tenured</td><td>3</td></tr>" in page
    assert "Students saved: 5" in page
    assert "Students wrongly referred: 7" in page
    assert "Lounge guesses: 14 of 20" in page


def test_an_ending_not_reached_shows_zero(app, client, sign_in):
    sign_in("mei-chen")
    set_stats(app)

    page = client.get("/profile").text

    assert "<tr><td>Whistleblower</td><td>0</td></tr>" in page
    assert "<tr><td>Model employee</td><td>0</td></tr>" in page


def test_the_profile_is_in_the_library(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/profile").text

    assert '<span class="taskbar-place">Library</span>' in page


def test_reset_story_asks_first_and_changes_nothing(app, client, sign_in):
    sign_in("mei-chen")
    replace_run(app, A_RUN)

    page = client.get("/profile/reset").text

    assert "Throw away your story? Your stats stay." in page
    assert 'method="post" action="/profile/reset">' in page
    assert '<a class="button" href="/profile">Back</a>' in page
    assert '<span class="taskbar-place">Library</span>' in page
    assert '<input type="hidden" name="day" value="2">' in page
    assert '<input type="hidden" name="stage" value="memo">' in page
    assert '<input type="hidden" name="run" value="a1b2c3d4e5f60718">' in page
    assert "8841203957" not in page
    assert find_player(app)["story_run"] == A_RUN


def test_the_reset_question_with_no_run_goes_back_to_the_profile(client, sign_in):
    sign_in("mei-chen")

    response = client.get("/profile/reset")

    assert response.headers["Location"] == "/profile"


def test_the_profile_offers_reset_only_with_a_run(app, client, sign_in):
    sign_in("mei-chen")
    no_run = client.get("/profile").text
    replace_run(app, A_RUN)

    with_run = client.get("/profile").text

    assert '<button type="button" disabled>Reset story</button>' in no_run
    assert '<a class="button" href="/profile/reset">Reset story</a>' in with_run


def test_reset_story_clears_the_run_and_leaves_the_stats(app, client, sign_in):
    sign_in("mei-chen")
    set_stats(app)
    replace_run(app, A_RUN)

    response = client.post("/profile/reset", data=A_RUN_PAGE)

    assert response.headers["Location"] == "/profile"
    assert find_player(app)["story_run"] is None
    assert find_player(app)["stats"] == STATS


def test_reset_story_counts_an_ending_never_finished(app, client, sign_in):
    sign_in("mei-chen")
    set_stats(app)
    ended = {
        **A_RUN,
        "stage": "ended",
        "day": 5,
        "ending": "tenured",
        "policy_score": 300,
        "students_wrongly_referred": 1,
        "flags": ["saved_mei", "mei_graded"],
    }
    replace_run(app, ended)

    client.post("/profile/reset", data={**A_RUN_PAGE, "day": 5, "stage": "ended"})

    assert find_player(app)["story_run"] is None
    assert find_player(app)["stats"] == {
        **STATS,
        "stories_finished": 5,
        "best_score": 300,
        "endings_reached": {"fired": 1, "tenured": 4},
        "students_saved": 6,
        "students_wrongly_referred": 8,
    }


@pytest.mark.parametrize(
    "page_shown",
    [{**A_RUN_PAGE, "day": 1}, {**A_RUN_PAGE, "stage": "shift"}, {}],
    ids=["old_day", "old_stage", "no_page"],
)
def test_an_old_reset_question_changes_nothing(app, client, sign_in, page_shown):
    sign_in("mei-chen")
    replace_run(app, A_RUN)

    client.post("/profile/reset", data=page_shown)

    assert find_player(app)["story_run"] == A_RUN


def test_an_old_reset_question_leaves_a_newer_story_at_the_same_page(
    app, client, sign_in
):
    sign_in("mei-chen")
    replace_run(app, A_RUN)
    newer_run = {**A_RUN, "seed": 2, "run_id": "0f1e2d3c4b5a6978"}
    replace_run(app, newer_run)

    client.post("/profile/reset", data=A_RUN_PAGE)

    assert find_player(app)["story_run"] == newer_run


@pytest.mark.parametrize(
    "page_shown",
    [{"day": 2, "stage": "memo"}, {"day": 2, "stage": "memo", "run": ""}],
    ids=["no_run", "empty_run"],
)
def test_a_run_without_a_run_id_is_never_reset(app, client, sign_in, page_shown):
    sign_in("mei-chen")
    no_id = {"seed": 1, "stage": "memo", "day": 2}
    replace_run(app, no_id)

    question = client.get("/profile/reset").text
    client.post("/profile/reset", data=page_shown)

    assert '<input type="hidden" name="run" value="">' in question
    assert find_player(app)["story_run"] == no_id


def test_reset_story_changes_only_your_own_run(app, client, sign_in):
    sign_in("kai-lee")
    other_run = {"$set": {"story_run": A_RUN}}
    players_in_database(app).update_one({"username": "kai-lee"}, other_run)
    sign_in("mei-chen")
    replace_run(app, A_RUN)

    client.post("/profile/reset", data=A_RUN_PAGE)

    assert find_player(app, "kai-lee")["story_run"] == A_RUN
    assert find_player(app)["story_run"] is None


def test_every_avatar_has_an_image_file(client, sign_in):
    sign_in("mei-chen")

    images = AVATAR_IMAGE.findall(client.get("/character").text)

    assert [avatar for avatar, _ in images] == list(CHARACTER_CHOICES["avatar"])
    for avatar, path in images:
        with client.get(path) as response:
            assert response.status_code == 200, (avatar, path)


def test_reset_story_with_no_run_changes_nothing(app, client, sign_in):
    sign_in("mei-chen")
    before = find_player(app)

    response = client.post("/profile/reset")

    assert response.status_code == 302
    assert find_player(app) == before


def set_character(app, username="mei-chen"):
    """Give a player the character from the top of this file."""
    change = {"$set": {"character": CHARACTER}}
    players_in_database(app).update_one({"username": username}, change)


def read_places(client):
    """List each place on the map as a pair of its link and its name."""
    return PLACE.findall(client.get("/map").text)


def test_a_player_without_a_character_is_sent_to_the_creator(client, sign_in):
    sign_in("mei-chen")

    response = client.get("/map")

    assert response.headers["Location"] == "/character"


def test_the_map_is_the_desktop_with_the_five_places(app, client, sign_in):
    sign_in("mei-chen")
    set_character(app)

    page = client.get("/map").text

    assert '<main class="desktop" data-layout="map">' in page
    assert '<span class="taskbar-place">Campus</span>' in page
    assert read_places(client) == [
        ("/run", "Dean&#39;s office"),
        ("/run", "Your office"),
        ("/run", "Registrar"),
        ("/lounges", "Faculty lounge"),
        ("/profile", "Library"),
    ]


@pytest.mark.parametrize("stage", ["memo", "shift", "report", "ended"])
def test_the_faculty_lounge_always_opens_peer_review(app, client, sign_in, stage):
    sign_in("mei-chen")
    set_character(app)
    replace_run(app, {"seed": 1, "stage": stage, "day": 1})

    places = dict((name, link) for link, name in read_places(client))

    assert places["Faculty lounge"] == "/lounges"


def test_with_no_run_the_story_places_go_home(app, client, sign_in):
    sign_in("mei-chen")
    set_character(app)

    places = dict((name, link) for link, name in read_places(client))

    for name in STORY_PLACES:
        assert client.get(places[name]).headers["Location"] == "/", name


def test_choosing_from_the_lists_stores_the_character(app, client, sign_in):
    sign_in("mei-chen")

    response = client.post("/character", data=CHARACTER)

    assert response.headers["Location"] == "/map"
    assert find_player(app)["character"] == CHARACTER


@pytest.mark.parametrize("field", ["name", "avatar", "title"])
@pytest.mark.parametrize("value", ["Professor Moriarty", "", None])
def test_anything_off_the_lists_is_refused(app, client, sign_in, field, value):
    sign_in("mei-chen")
    form = {**CHARACTER, field: value}
    if value is None:
        del form[field]

    response = client.post("/character", data=form)

    assert response.status_code == 400
    assert "Pick from the list." in response.text
    assert find_player(app)["character"] is None


def test_a_character_is_chosen_once(app, client, sign_in):
    sign_in("mei-chen")
    client.post("/character", data=CHARACTER)
    other = {"name": "Professor Alder", "avatar": "beard", "title": "Adjunct"}

    client.post("/character", data=other)

    assert find_player(app)["character"] == CHARACTER


def test_the_creator_sends_a_player_with_a_character_to_the_map(app, client, sign_in):
    sign_in("mei-chen")
    set_character(app)

    assert client.get("/character").headers["Location"] == "/map"


def test_the_creator_offers_every_choice(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/character").text

    for field, choices in CHARACTER_CHOICES.items():
        for choice in choices:
            assert f'name="{field}" value="{choice}"' in page
    assert "Bow tie" in page


def test_the_profile_shows_the_character(app, client, sign_in):
    sign_in("mei-chen")
    set_character(app)

    page = client.get("/profile").text

    assert '<img src="/static/icons/avatar-bow-tie.svg" alt="Bow tie">' in page
    assert "<b>Professor Iwata</b>, Lecturer" in page


def test_home_always_offers_the_campus_map(app, client, sign_in):
    sign_in("mei-chen")
    no_run = client.get("/").text
    replace_run(app, A_RUN)

    with_run = client.get("/").text

    link = '<a class="button menu-item" href="/map" data-default="true">'
    assert link in no_run
    assert "<b>Campus map</b>" in no_run
    assert link in with_run
    assert "<b>Continue</b>" in with_run


def test_a_lounge_question_still_says_peer_review(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)
    sign_in("kai-lee")

    page = client.get(f"/lounges/{code}").text

    assert '<span class="taskbar-place">Peer Review</span>' in page


def test_the_hosts_close_question_still_says_peer_review(client, sign_in):
    sign_in("mei-chen")
    code = open_lounge(client)

    page = client.get(f"/lounges/{code}/leave").text

    assert "for everyone?" in page
    assert '<span class="taskbar-place">Peer Review</span>' in page
