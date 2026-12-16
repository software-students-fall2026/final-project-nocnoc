import secrets
from datetime import timedelta

from flask import (
    Blueprint,
    abort,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.clock import count_seconds_left, now
from app.desk import build_desk, describe_violation, file_day, find_paper
from app.endings import ENDINGS, choose_ending, count_saved_students, write_epilogues
from app.login import login_required, players_collection
from app.mailroom_client import fetch_batch, fetch_rulebook
from app.report import build_report
from app.scoring import patience_change, policy_points, truth_change

FIRST_DAY = 0
LAST_DAY = 5
PATIENCE_AT_START = 3
SHIFT_LENGTH = timedelta(minutes=2)
DECISIONS = {"graded", "referred"}
AUTOMATIC_STAMP = {"decision": "graded", "is_automatic": True}
# MongoDB stores whole numbers of up to 63 bits and a sign.
SEED_BITS = 63
# The run id is random and says nothing about the seed, so the browser may see it.
RUN_ID_BYTES = 8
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
    "rulebook": [],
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


def match_stage(run, stage):
    """Match nothing once another tab has moved the run on."""
    return {
        **match_run(run),
        "story_run.day": run["day"],
        "story_run.stage": stage,
    }


def start_run():
    """Count an ending the player never pressed Finish on, so no ending is lost."""
    old_run = find_run()
    seed = secrets.randbits(SEED_BITS)
    batch = fetch_batch(FIRST_DAY, [], seed)
    run_id = secrets.token_hex(RUN_ID_BYTES)
    run = {**NEW_RUN, "seed": seed, "run_id": run_id, "memo": batch["memo"]}
    if old_run is None:
        match = match_run(None)
    elif old_run["stage"] == "ended":
        finish_run(old_run)
        match = match_run(None)
    else:
        match = {**match_run(old_run), "story_run.stage": {"$ne": "ended"}}

    players_collection().update_one(match, {"$set": {"story_run": run}})


def begin_shift(run):
    batch = fetch_batch(run["day"], run["flags"], run["seed"])
    papers = [{**paper, "your_stamp": None} for paper in batch["papers"]]
    rules = fetch_rulebook(run["day"])["rules"]
    is_timed = run["day"] != FIRST_DAY

    shift = {
        "story_run.stage": "shift",
        "story_run.papers_today": papers,
        "story_run.rulebook": [rule["text"] for rule in rules],
        "story_run.shift_ends_at": now() + SHIFT_LENGTH if is_timed else None,
    }
    players_collection().update_one(match_stage(run, "memo"), {"$set": shift})


def stamp_paper(run, paper, stamp):
    """One update holds the stamp and its score, so a double click scores once."""
    unstamped = {"$elemMatch": {"id": paper["id"], "your_stamp": None}}
    match = {**match_stage(run, "shift"), "story_run.papers_today": unstamped}
    new_flags = paper["answer_key"][f"if_{stamp['decision']}_set_flags"]
    if stamp.get("is_automatic"):
        new_flags = []

    change = {
        "$set": {"story_run.papers_today.$.your_stamp": stamp},
        "$inc": score_stamp(stamp, paper["answer_key"]),
        "$addToSet": {"story_run.flags": {"$each": new_flags}},
    }
    result = players_collection().update_one(match, change)

    return result.matched_count == 1


def score_stamp(stamp, answer_key):
    policy_says = answer_key["policy_says"]
    deserves_referral = answer_key["deserves_referral"]
    points = policy_points(stamp, policy_says)
    is_wrong_referral = stamp["decision"] == "referred" and not deserves_referral

    return {
        "story_run.policy_score": points,
        "story_run.points_earned": points,
        "story_run.patience": patience_change(stamp, policy_says),
        "story_run.truth_ledger": truth_change(stamp["decision"], deserves_referral),
        "story_run.students_wrongly_referred": int(is_wrong_referral),
    }


def is_shift_over(run):
    is_done = all(paper["your_stamp"] for paper in run["papers_today"])

    is_time_up = count_seconds_left(run["shift_ends_at"]) == 0

    return is_done or run["patience"] <= 0 or is_time_up


def end_shift(run):
    """Automatic stamps may take Patience below 0. The report starts from 0."""
    for paper in run["papers_today"]:
        stamp_paper(run, paper, AUTOMATIC_STAMP)

    report = {"$set": {"story_run.stage": "report"}, "$max": {"story_run.patience": 0}}
    players_collection().update_one(match_stage(run, "shift"), report)


def leave_report(run):
    if is_run_over(run):
        ending = {"story_run.stage": "ended", "story_run.ending": choose_ending(run)}
        players_collection().update_one(match_stage(run, "report"), {"$set": ending})
        return

    shop = {"$set": {"story_run.stage": "shop"}}
    players_collection().update_one(match_stage(run, "report"), shop)


def is_run_over(run):
    if run["day"] == LAST_DAY:
        return True

    return run["patience"] <= 0 or "referred_dean" in run["flags"]


def finish_run(run):
    """One update adds the stats and clears the run, so a second finish does nothing."""
    stats = {
        "stats.stories_finished": 1,
        f"stats.endings_reached.{run['ending']}": 1,
        "stats.students_saved": count_saved_students(run["flags"]),
        "stats.students_wrongly_referred": run["students_wrongly_referred"],
    }
    change = {
        "$inc": stats,
        "$max": {"stats.best_score": run["points_earned"]},
        "$set": {"story_run": None},
    }
    players_collection().update_one(match_stage(run, "ended"), change)


def begin_next_day(run):
    day = run["day"] + 1
    batch = fetch_batch(day, run["flags"], run["seed"])

    morning = {
        "story_run.stage": "memo",
        "story_run.day": day,
        "story_run.memo": batch["memo"],
        "story_run.papers_today": [],
    }
    change = {
        "$set": morning,
        "$push": {"story_run.filing_cabinet": file_day(run)},
    }
    players_collection().update_one(match_stage(run, "shop"), change)


def show_memo(run):
    return render_template("memo.html", day=run["day"], memo=run["memo"])


def show_shift(run):
    desk = build_desk(run, request.args.get("paper"), request.args.get("stamped"))
    return render_template("shift.html", **desk)


def show_report(run):
    return render_template(
        "report.html",
        day=run["day"],
        policy_score=run["policy_score"],
        patience=run["patience"],
        truth_ledger=run["truth_ledger"],
        is_run_over=is_run_over(run),
        report=build_report(run["papers_today"]),
        notice=describe_violation(run["papers_today"], request.args.get("stamped")),
    )


def show_shop(run):
    return render_template(
        "shop.html", day=run["day"], policy_score=run["policy_score"]
    )


def show_ending(run):
    return render_template(
        "ending.html",
        day=run["day"],
        ending=ENDINGS[run["ending"]],
        epilogues=write_epilogues(run["flags"]),
    )


PAGES = {
    "memo": show_memo,
    "shift": show_shift,
    "report": show_report,
    "shop": show_shop,
    "ended": show_ending,
}
NEXT_STEPS = {"memo": begin_shift, "report": leave_report, "shop": begin_next_day}


@blueprint.get("/run")
@login_required
def show_run():
    run = find_run()
    if run is None:
        return redirect(url_for("players.show_home"))

    if run["stage"] == "shift" and is_shift_over(run):
        end_shift(run)
        return redirect(
            url_for("story_run.show_run", stamped=request.args.get("stamped"))
        )

    return PAGES[run["stage"]](run)


@blueprint.post("/run/start")
@login_required
def start():
    start_run()
    return redirect(url_for("story_run.show_run"))


@blueprint.post("/run/stamp")
@login_required
def stamp_one_paper():
    decision = request.form.get("decision")
    if decision not in DECISIONS:
        abort(400)

    run = find_run()
    papers = [] if run is None else run["papers_today"]
    paper = find_paper(papers, request.form.get("paper"))
    if (
        paper is None
        or is_shift_over(run)
        or not stamp_paper(run, paper, {"decision": decision})
    ):
        return redirect(url_for("story_run.show_run"))

    return redirect(url_for("story_run.show_run", stamped=paper["id"]))


@blueprint.post("/run/advance")
@login_required
def advance():
    run = find_run()
    if run is not None and is_page_current(run) and run["stage"] in NEXT_STEPS:
        NEXT_STEPS[run["stage"]](run)

    return redirect(url_for("story_run.show_run"))


@blueprint.post("/run/finish")
@login_required
def finish():
    run = find_run()
    if run is not None and run["stage"] == "ended":
        finish_run(run)

    return redirect(url_for("players.show_home"))


def is_page_current(run):
    """A double click or an old tab shows a day or stage the run has left."""
    page = (request.form.get("day"), request.form.get("stage"))

    return page == (str(run["day"]), run["stage"])
