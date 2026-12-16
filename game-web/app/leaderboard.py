"""The leaderboard page: the players with the best scores."""

from flask import Blueprint, render_template
from pymongo import ASCENDING, DESCENDING

from app.login import login_required, players_collection

TOP_PLAYERS = 20
# A tie goes to the username first in the alphabet, so the order never changes.
RANKING = [("stats.best_score", DESCENDING), ("username", ASCENDING)]

blueprint = Blueprint("leaderboard", __name__)


@blueprint.get("/leaderboard")
@login_required
def show_leaderboard():
    """Show the top players, highest best score first."""
    return render_template("leaderboard.html", rows=find_top_players())


def find_top_players():
    """Read only the name and score, so nothing else can reach the page."""
    players = (
        players_collection()
        .find(
            {"stats.best_score": {"$gt": 0}},
            {"_id": 0, "username": 1, "stats.best_score": 1},
        )
        .sort(RANKING)
        .limit(TOP_PLAYERS)
    )

    return [describe_row(player) for player in players]


def describe_row(player):
    """Turn a stored player into the name and score of one row."""
    return {"username": player["username"], "score": player["stats"]["best_score"]}
