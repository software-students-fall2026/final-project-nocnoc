import secrets

from flask import Blueprint, redirect, render_template, session, url_for

from app.login import login_required, players_collection
from app.mailroom_client import fetch_batch

FIRST_DAY = 0
PATIENCE_AT_START = 3
# MongoDB stores whole numbers of up to 63 bits and a sign.
SEED_BITS = 63
NEW_RUN = {
    "stage": "memo",
    "day": FIRST_DAY,
    "policy_score": 0,
    "points_earned": 0,
    "patience": PATIENCE_AT_START,
    "truth_ledger": 0,
    "students_wrongly_referred": 0,
    "baskets_bought": 0,
    "flags": [],
    "upgrades": [],
    "shift_ends_at": None,
    "papers_today": [],
    "filing_cabinet": [],
    "ending": None,
}

blueprint = Blueprint("story_run", __name__)


def find_run():
    player = players_collection().find_one(
        {"username": session["username"]}, {"story_run": 1}
    )

    return player["story_run"]


def match_run(run):
    """Match nothing once another tab has started a newer run."""
    player = {"username": session["username"]}
    if run is None:
        return {**player, "story_run": None}

    return {**player, "story_run.seed": run["seed"]}


def start_run():
    old_run = find_run()
    seed = secrets.randbits(SEED_BITS)
    batch = fetch_batch(FIRST_DAY, [], seed)
    run = {**NEW_RUN, "seed": seed, "memo": batch["memo"]}

    players_collection().update_one(match_run(old_run), {"$set": {"story_run": run}})


def begin_shift(run):
    batch = fetch_batch(run["day"], run["flags"], run["seed"])
    papers = [{**paper, "your_stamp": None} for paper in batch["papers"]]

    same_memo = {
        **match_run(run),
        "story_run.day": run["day"],
        "story_run.stage": "memo",
    }
    shift = {"story_run.stage": "shift", "story_run.papers_today": papers}
    players_collection().update_one(same_memo, {"$set": shift})


@blueprint.get("/run")
@login_required
def show_run():
    run = find_run()
    if run is None:
        return redirect(url_for("players.show_home"))

    if run["stage"] == "memo":
        return render_template("memo.html", day=run["day"], memo=run["memo"])

    papers = [paper["shown_to_player"] for paper in run["papers_today"]]

    return render_template("shift.html", day=run["day"], papers=papers)


@blueprint.post("/run/start")
@login_required
def start():
    start_run()
    return redirect(url_for("story_run.show_run"))


@blueprint.post("/run/advance")
@login_required
def advance():
    run = find_run()
    if run is not None and run["stage"] == "memo":
        begin_shift(run)

    return redirect(url_for("story_run.show_run"))
