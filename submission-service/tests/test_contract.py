"""Tests that a day 1 batch and rulebook match the fixture both services share."""

from datetime import datetime
import json
from pathlib import Path
import re

import pytest
import yaml

from app import create_app

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "batch_day1.json"
BATCH_DAY1 = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
BATCH_REQUEST = {"day": 1, "flags": [], "seed": 8841203957}
PAPER_ID_PATTERN = re.compile(r"p[0-9a-f]{5}")
NONE = type(None)

# Story file name, student and role for each story paper in the fixture.
STORIES = [
    ("gus", "Gus Halloran", "meet"),
    ("dana", "Dana Okafor", "pressure"),
    ("mei", "Mei Chen", "meet"),
]
COURSES_YAML = """courses:
  - code: DBS 210
    title: Database Systems
    word_limit: 800
    library: ["Keys, Joins and Other Promises"]
    assignments:
      - {day: 1, deadline: "2026-12-07T23:59:00"}
  - code: SWE 330
    title: Software Engineering
    word_limit: 800
    library: ["The Retrospective Handbook"]
    assignments:
      - {day: 1, deadline: "2026-12-07T23:59:00"}
  - code: HCI 120
    title: Human-Computer Interaction
    word_limit: 1000
    library: ["Where the Users Gave Up"]
    assignments:
      - {day: 1, deadline: "2026-12-07T23:59:00"}
"""
ROSTER_YAML = """roster:
  - {name: Gus Halloran, student_id: S-41588}
  - {name: Dana Okafor, student_id: S-41377}
  - {name: Mei Chen, student_id: S-41402}
  - {name: Priya Nandakumar, student_id: S-41293}
  - {name: Tom Reyes, student_id: S-41455}
  - {name: Omar Haddad, student_id: S-41244}
  - {name: Hannah Weiss, student_id: S-41258}
"""
PHRASES_YAML = """phrases:
  - "I hope this helps!"
  - "As an AI language model"
  - "Delve into"
  - "It is important to note that"
  - "In today's fast-paced world"
"""
FRAGMENT = "Sentence {} gives one plain idea from the reading in my own words."
FRAGMENT_COUNT = 30
FRAGMENTS = [FRAGMENT.format(number) for number in range(FRAGMENT_COUNT)]
FRAGMENTS_YAML = yaml.safe_dump({"fragments": FRAGMENTS})
RULEBOOK_DAY1 = {
    "day": 1,
    "rules": [
        {"name": "staff_exempt", "text": "Staff papers are not reviewed."},
        {"name": "my_courses", "text": "Review only papers for your own courses."},
        {
            "name": "on_time",
            "text": "Refer any paper submitted after the course deadline.",
        },
        {
            "name": "on_roster",
            "text": "Refer any paper from a student who is not on the roster.",
        },
        {"name": "word_limit", "text": "Refer any paper over the course word limit."},
    ],
}
VALUE_TYPES = [
    ("shown_to_player", "kind", (str,)),
    ("shown_to_player", "student", (str,)),
    ("shown_to_player", "student_id", (str, NONE)),
    ("shown_to_player", "is_staff", (bool,)),
    ("shown_to_player", "course", (str,)),
    ("shown_to_player", "submitted", (str,)),
    ("shown_to_player", "word_count", (int,)),
    ("shown_to_player", "detector_score", (int, NONE)),
    ("shown_to_player", "excerpt", (str,)),
    ("shown_to_player", "references", (list,)),
    ("answer_key", "policy_says", (dict,)),
    ("answer_key", "deserves_referral", (bool,)),
    ("answer_key", "really_ai_written", (bool,)),
    ("answer_key", "grievance", (str, NONE)),
    ("answer_key", "if_graded_set_flags", (list,)),
    ("answer_key", "if_referred_set_flags", (list,)),
]
STRING_LISTS = [
    ("shown_to_player", "references"),
    ("answer_key", "if_graded_set_flags"),
    ("answer_key", "if_referred_set_flags"),
]
REASON_TYPES = {"graded": NONE, "referred": str}


def find_papers(batch, student):
    """Return the papers in the batch from this student."""
    papers = []
    for paper in batch["papers"]:
        if paper["shown_to_player"]["student"] == student:
            papers.append(paper)

    return papers


def find_fixture_paper(student):
    """Return the fixture's first paper from this student."""
    return find_papers(BATCH_DAY1, student)[0]


def make_week_yaml():
    """Build week.yaml for day 1 from the fixture memo and the contract rulebook."""
    day = {
        "day": 1,
        "memo": BATCH_DAY1["memo"],
        "rules_in_force": [rule["name"] for rule in RULEBOOK_DAY1["rules"]],
        "generated_papers": ["roster_typo", "policy_gets_right"],
    }

    return yaml.safe_dump({"days": [day]}, sort_keys=False)


def make_story_yaml(story, student, role):
    """Build a story file whose one paper is the student's paper in the fixture."""
    fixture_paper = find_fixture_paper(student)
    story_paper = {
        "id": f"{story}-day-1",
        "day": 1,
        "role": role,
        "appears_only_if_flags": [],
        "clue": None,
        "paper": fixture_paper["shown_to_player"],
        "answer_key": fixture_paper["answer_key"],
    }
    story_content = {"story": story, "student": student, "papers": [story_paper]}

    return yaml.safe_dump(story_content, sort_keys=False)


def without_id(paper):
    """Return the paper without its id, so it can be compared with the fixture's."""
    return {key: value for key, value in paper.items() if key != "id"}


@pytest.fixture(name="day1_content_dir")
def make_day1_content_dir(tmp_path):
    """Write day 1 content built from the fixture into a temporary folder."""
    content_files = {
        "week.yaml": make_week_yaml(),
        "courses.yaml": COURSES_YAML,
        "roster.yaml": ROSTER_YAML,
        "phrases.yaml": PHRASES_YAML,
        "fragments.yaml": FRAGMENTS_YAML,
    }
    for story, student, role in STORIES:
        content_files[f"stories/{story}.yaml"] = make_story_yaml(story, student, role)

    for name, text in content_files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    return tmp_path


@pytest.fixture(name="day1_client")
def make_day1_client(day1_content_dir, monkeypatch):
    """Return a test client for an app that loads the day 1 content."""
    monkeypatch.setattr("app.content.CONTENT_DIRECTORY", day1_content_dir)

    return create_app({"TESTING": True}).test_client()


@pytest.fixture(name="batch")
def make_batch(day1_client):
    """Return the batch the day 1 app gives for the contract's request."""
    return day1_client.post("/api/batches", json=BATCH_REQUEST).json


def test_contract_request_is_accepted(day1_client):
    response = day1_client.post("/api/batches", json=BATCH_REQUEST)

    assert response.status_code == 200


def test_batch_has_fixture_day_memo_and_paper_count(batch):
    assert batch.keys() == BATCH_DAY1.keys()
    assert batch["day"] == BATCH_DAY1["day"]
    assert batch["memo"] == BATCH_DAY1["memo"]
    assert len(batch["papers"]) == len(BATCH_DAY1["papers"])


def test_every_paper_has_fixture_paper_keys(batch):
    fixture_paper = BATCH_DAY1["papers"][0]
    for paper in batch["papers"]:
        assert paper.keys() == fixture_paper.keys()


@pytest.mark.parametrize("part", ["shown_to_player", "answer_key"])
def test_every_paper_part_has_fixture_keys(batch, part):
    fixture_part = BATCH_DAY1["papers"][0][part]
    for paper in batch["papers"]:
        assert paper[part].keys() == fixture_part.keys()


@pytest.mark.parametrize("part, key, types", VALUE_TYPES)
def test_every_value_has_contract_type(batch, part, key, types):
    for paper in batch["papers"]:
        assert type(paper[part][key]) in types


@pytest.mark.parametrize("part, key", STRING_LISTS)
def test_lists_hold_only_strings(batch, part, key):
    for paper in batch["papers"]:
        assert all(isinstance(value, str) for value in paper[part][key])


def test_submitted_is_iso_time_with_seconds_and_no_offset(batch):
    for paper in batch["papers"]:
        submitted = paper["shown_to_player"]["submitted"]
        submitted_time = datetime.fromisoformat(submitted)

        assert submitted_time.tzinfo is None
        assert submitted_time.isoformat() == submitted


def test_policy_says_reason_is_null_only_when_graded(batch):
    for paper in batch["papers"]:
        policy_says = paper["answer_key"]["policy_says"]

        assert policy_says.keys() == {"decision", "reason"}
        assert policy_says["decision"] in REASON_TYPES
        assert isinstance(policy_says["reason"], REASON_TYPES[policy_says["decision"]])


def test_grievance_is_text_only_when_paper_deserves_no_referral(batch):
    for paper in batch["papers"]:
        answer_key = paper["answer_key"]

        if answer_key["deserves_referral"]:
            assert answer_key["grievance"] is None
        else:
            assert isinstance(answer_key["grievance"], str)


@pytest.mark.parametrize("student", [student for _, student, _ in STORIES])
def test_story_paper_matches_fixture_except_id(batch, student):
    story_papers = [without_id(paper) for paper in find_papers(batch, student)]

    assert story_papers == [without_id(find_fixture_paper(student))]


def test_paper_ids_are_opaque_and_unique(batch):
    paper_ids = [paper["id"] for paper in batch["papers"]]

    assert all(PAPER_ID_PATTERN.fullmatch(paper_id) for paper_id in paper_ids)
    assert len(set(paper_ids)) == len(paper_ids)


def test_day1_rulebook_matches_contract(day1_client):
    response = day1_client.get("/api/rulebook/1")

    assert response.status_code == 200
    assert response.json == RULEBOOK_DAY1
