"""Tests for the leaderboard: ranking, ties, the top twenty, hidden fields."""

import re

import pytest

from tests.run_helpers import players_in_database

ROW = re.compile(r"<tr><td>([^<]*)</td><td>([^<]*)</td></tr>")


def add_player(app, sign_in, username, best_score, **stats):
    """Sign a new player in and set their best score and other stats."""
    sign_in(username)
    change = {"stats.best_score": best_score}
    change.update({f"stats.{name}": value for name, value in stats.items()})
    players_in_database(app).update_one({"username": username}, {"$set": change})


def read_rows(client):
    """Return each leaderboard row as a pair of username and score."""
    return ROW.findall(client.get("/leaderboard").text)


def test_players_are_ranked_by_best_score(app, client, sign_in):
    add_player(app, sign_in, "mei-chen", 120)
    add_player(app, sign_in, "kai-lee", 300)
    add_player(app, sign_in, "dana-okafor", 210)

    assert read_rows(client) == [
        ("kai-lee", "300"),
        ("dana-okafor", "210"),
        ("mei-chen", "120"),
    ]


def test_a_tie_goes_to_the_first_username(app, client, sign_in):
    add_player(app, sign_in, "mei-chen", 200)
    add_player(app, sign_in, "dana-okafor", 200)

    assert read_rows(client) == [("dana-okafor", "200"), ("mei-chen", "200")]


def test_each_row_shows_only_the_username_and_the_score(app, client, sign_in):
    add_player(app, sign_in, "kai-lee", 300, stories_finished=9, students_saved=77)
    character = {"name": "Professor Iwata", "avatar": "beard", "title": "Lecturer"}
    change = {"$set": {"character": character}}
    players_in_database(app).update_one({"username": "kai-lee"}, change)

    page = client.get("/leaderboard").text

    assert read_rows(client) == [("kai-lee", "300")]
    assert "<tr><th>Player</th><th>Best score</th></tr>" in page
    assert "Professor Iwata" not in page
    assert ">9<" not in page
    assert "77" not in page


@pytest.mark.parametrize("path", ["/leaderboard", "/profile", "/map", "/character"])
def test_no_new_page_shows_a_password_hash_or_token(app, client, sign_in, path):
    add_player(app, sign_in, "kai-lee", 300)
    add_player(app, sign_in, "mei-chen", 120)

    page = client.get(path).text

    for username in ("kai-lee", "mei-chen"):
        assert f"token-for-{username}" not in page, path
    assert "not-a-real-hash" not in page, path


def test_a_player_with_no_score_is_left_out(app, client, sign_in):
    add_player(app, sign_in, "mei-chen", 0)
    add_player(app, sign_in, "kai-lee", 10)

    assert read_rows(client) == [("kai-lee", "10")]


def test_only_the_top_twenty_are_shown(app, client, sign_in):
    for number in range(1, 23):
        add_player(app, sign_in, f"player-{number:02}", number * 10)

    rows = read_rows(client)

    assert len(rows) == 20
    assert rows[0] == ("player-22", "220")
    assert rows[-1] == ("player-03", "30")


def test_no_scores_yet(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/leaderboard").text

    assert "No scores yet." in page
    assert not ROW.findall(page)


def test_the_profile_links_to_the_leaderboard(client, sign_in):
    sign_in("mei-chen")

    page = client.get("/profile").text

    assert '<a class="button" href="/leaderboard">Leaderboard</a>' in page
