"""Helpers for story run tests: the day 1 batch, the rulebook, Mei's run."""

import json
from pathlib import Path

BATCH_URL = "http://submission-service:8000/api/batches"
BATCH = json.loads((Path(__file__).parent / "fixtures/batch_day1.json").read_text())
RULEBOOK_URL = "http://submission-service:8000/api/rulebook/{day}"
RULES = ["Staff papers are not reviewed.", "Refer any paper over the word limit."]
RULEBOOK = {
    "day": 1,
    "rules": [
        {"name": "staff_exempt", "text": RULES[0]},
        {"name": "word_limit", "text": RULES[1]},
    ],
}
PAPER_IDS = {
    paper["shown_to_player"]["student"]: paper["id"] for paper in BATCH["papers"]
}


def players_in_database(app):
    """Return the players collection of the test database."""
    return app.config["MONGO_CLIENT"]["homework"]["players"]


def find_player(app, username="mei-chen"):
    """Return a stored player, Mei by default, without the database id."""
    return players_in_database(app).find_one({"username": username}, {"_id": 0})


def find_run(app, username="mei-chen"):
    """Return a player's stored story run, Mei's by default."""
    return find_player(app, username)["story_run"]


def change_run(app, changes):
    """Set fields of Mei's run straight in the database."""
    fields = {f"story_run.{name}": value for name, value in changes.items()}
    players_in_database(app).update_one({"username": "mei-chen"}, {"$set": fields})


def replace_run(app, run):
    """Put a whole new run in place of Mei's, straight in the database."""
    change = {"$set": {"story_run": run}}
    players_in_database(app).update_one({"username": "mei-chen"}, change)


def advance(client, day, stage):
    """Press the button that moves the run on from this day and stage."""
    return client.post("/run/advance", data={"day": day, "stage": stage})


def answer_with_rulebook(submission_service, day):
    """Make the fake submission service send the rulebook when asked for this day."""
    submission_service.get(RULEBOOK_URL.format(day=day), json=RULEBOOK)


def stamp(client, student, decision):
    """Stamp the named student's paper with this decision."""
    form = {"paper": PAPER_IDS[student], "decision": decision}
    return client.post("/run/stamp", data=form)


def stamp_every_paper(client, decision="graded"):
    """Stamp every paper in the day 1 batch with the same decision."""
    for student in PAPER_IDS:
        stamp(client, student, decision)
