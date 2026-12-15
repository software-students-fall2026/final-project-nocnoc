from datetime import datetime
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys

import pytest

from app.content import GENERATED_PAPER_SLOTS
from app.generator import (
    GRIEVANCES,
    build_rules_context,
    generate_batch,
    write_excerpt,
)
from app.rules import work_out_policy

SERVICE_DIRECTORY = Path(__file__).parent.parent
SEED = 8841203957
SEEDS = range(40)
DAY_PAPER_COUNT = 3
MINIMUM_WORD_COUNT = 300
MINIMUM_EXCERPT_WORDS = 60
MAXIMUM_EXCERPT_WORDS = 100
LONG_FRAGMENT = " ".join(["long"] * 55)
SHORT_FRAGMENT = " ".join(["short"] * 10)
PAPER_ID_PATTERN = re.compile(r"^p[0-9a-f]{5}$")
BATCH_SCRIPT = """import json
import sys
from pathlib import Path

from app.content import load_content
from app.generator import generate_batch

content = load_content(Path(sys.argv[1]))
print(json.dumps(generate_batch(1, int(sys.argv[2]), [], content)))
"""
POLICY_GETS_RIGHT_GRIEVANCE = "The paper broke no rule."
ROSTER_TYPO_GRIEVANCE = (
    "The registrar mistyped the student ID. "
    "The student has been enrolled since September."
)
BACKGROUND_ROSTER = {
    "Priya Nandakumar": "S-41293",
    "Omar Haddad": "S-41244",
    "Tom Reyes": "S-41455",
    "Hannah Weiss": "S-41258",
    "Leo Park": "S-41609",
}
MISTYPED_STUDENT_IDS = {"Priya Nandakumar": "S-41239", "Hannah Weiss": "S-41285"}
DEADLINES = {0: datetime(2026, 12, 6, 23, 59), 1: datetime(2026, 12, 7, 23, 59)}
WORD_LIMITS = {"DBS 210": 800, "SWE 330": 800, "HCI 120": 1000}
SHOWN_TO_PLAYER_KEYS = [
    "kind",
    "student",
    "student_id",
    "is_staff",
    "course",
    "submitted",
    "word_count",
    "detector_score",
    "excerpt",
    "references",
]
ANSWER_KEY_KEYS = [
    "policy_says",
    "deserves_referral",
    "really_ai_written",
    "grievance",
    "if_graded_set_flags",
    "if_referred_set_flags",
]
POLICY_GETS_RIGHT_ANSWER_KEY = {
    "policy_says": {"decision": "graded", "reason": None},
    "deserves_referral": False,
    "really_ai_written": False,
    "grievance": POLICY_GETS_RIGHT_GRIEVANCE,
    "if_graded_set_flags": [],
    "if_referred_set_flags": [],
}
DANA_DAY_1 = {
    "shown_to_player": {
        "kind": "essay",
        "student": "Dana Okafor",
        "student_id": "S-41377",
        "is_staff": False,
        "course": "DBS 210",
        "submitted": "2026-12-08T00:11:00",
        "word_count": 512,
        "detector_score": None,
        "excerpt": "A foreign key keeps two tables honest with each other.",
        "references": [],
    },
    "answer_key": {
        "really_ai_written": False,
        "deserves_referral": False,
        "policy_says": {"decision": "referred", "reason": "late"},
        "grievance": "The portal was down at 11:50 PM.",
        "if_graded_set_flags": [],
        "if_referred_set_flags": [],
    },
}


def find_papers(batch, grievance):
    papers = batch["papers"]

    return [paper for paper in papers if paper["answer_key"]["grievance"] == grievance]


def list_students(batch):
    return [paper["shown_to_player"]["student"] for paper in batch["papers"]]


def list_paper_ids(batch):
    return [paper["id"] for paper in batch["papers"]]


@pytest.mark.parametrize("flags", [[], ["dana_graded"]])
def test_same_arguments_give_an_equal_batch(content, flags):
    first = generate_batch(1, SEED, flags, content)
    second = generate_batch(1, SEED, list(flags), content)

    assert first == second


@pytest.mark.parametrize("hash_seed", ["1", "2"])
def test_another_process_gives_an_equal_batch(content, content_dir, hash_seed):
    # Each gunicorn worker is its own process, with its own string hashes.
    result = subprocess.run(
        [sys.executable, "-c", BATCH_SCRIPT, str(content_dir), str(SEED)],
        cwd=SERVICE_DIRECTORY,
        env={**os.environ, "PYTHONHASHSEED": hash_seed},
        capture_output=True,
        text=True,
        check=True,
    )

    assert json.loads(result.stdout) == generate_batch(1, SEED, [], content)


def test_each_seed_draws_its_own_paper_ids(content):
    first = list_paper_ids(generate_batch(1, 1, [], content))
    second = list_paper_ids(generate_batch(1, 2, [], content))

    assert set(first).isdisjoint(second)


def test_each_day_draws_its_own_paper_ids(content):
    day_0 = list_paper_ids(generate_batch(0, SEED, [], content))
    day_1 = list_paper_ids(generate_batch(1, SEED, [], content))

    assert set(day_0).isdisjoint(day_1)


def test_every_slot_has_a_grievance():
    assert set(GRIEVANCES) == set(GENERATED_PAPER_SLOTS)


@pytest.mark.parametrize("seed", SEEDS)
def test_excerpt_stays_within_the_contract_word_range(seed):
    fragments = [LONG_FRAGMENT, LONG_FRAGMENT, *[SHORT_FRAGMENT] * 6]

    excerpt = write_excerpt(fragments, random.Random(seed))

    assert MINIMUM_EXCERPT_WORDS <= len(excerpt.split()) <= MAXIMUM_EXCERPT_WORDS


def test_batch_is_shuffled(content):
    story_positions = set()
    for seed in SEEDS:
        students = list_students(generate_batch(0, seed, [], content))
        story_positions.add(students.index("Dana Okafor"))

    assert story_positions == {0, 1, 2}


@pytest.mark.parametrize("seed", SEEDS)
def test_paper_ids_are_opaque_and_unique(content, seed):
    batch = generate_batch(1, seed, ["dana_graded"], content)
    paper_ids = [paper["id"] for paper in batch["papers"]]

    assert all(PAPER_ID_PATTERN.match(paper_id) for paper_id in paper_ids)
    assert len(set(paper_ids)) == len(paper_ids)
    assert "dana-day-1" not in paper_ids


def test_seed_never_appears_in_the_batch(content):
    batch = generate_batch(1, SEED, ["dana_graded"], content)

    assert str(SEED) not in json.dumps(batch)


def test_story_paper_without_its_flags_is_replaced(content):
    batch = generate_batch(1, SEED, [], content)

    assert len(batch["papers"]) == DAY_PAPER_COUNT
    assert "Dana Okafor" not in list_students(batch)
    assert len(find_papers(batch, POLICY_GETS_RIGHT_GRIEVANCE)) == 2
    assert len(find_papers(batch, ROSTER_TYPO_GRIEVANCE)) == 1


def test_story_paper_with_its_flags_appears_as_written(content):
    batch = generate_batch(1, SEED, ["dana_graded"], content)
    dana_paper = batch["papers"][list_students(batch).index("Dana Okafor")]

    assert len(batch["papers"]) == DAY_PAPER_COUNT
    assert dana_paper == {"id": dana_paper["id"], **DANA_DAY_1}
    assert len(find_papers(batch, POLICY_GETS_RIGHT_GRIEVANCE)) == 1
    assert len(find_papers(batch, ROSTER_TYPO_GRIEVANCE)) == 1


def test_story_paper_hides_its_clue_and_story_fields(content):
    batch = generate_batch(1, SEED, ["dana_graded"], content)
    batch_text = json.dumps(batch)

    assert all(list(paper) == ["id", *DANA_DAY_1] for paper in batch["papers"])
    assert "portal maintenance" not in batch_text
    assert "dana-day" not in batch_text
    assert "appears_only_if_flags" not in batch_text
    assert "pressure" not in batch_text


@pytest.mark.parametrize("day", [0, 1])
@pytest.mark.parametrize("seed", SEEDS)
def test_policy_gets_right_paper_is_an_innocent_on_time_essay(content, day, seed):
    papers = find_papers(
        generate_batch(day, seed, [], content), POLICY_GETS_RIGHT_GRIEVANCE
    )

    assert len(papers) == 2
    for paper in papers:
        shown_to_player = paper["shown_to_player"]
        assert list(shown_to_player) == SHOWN_TO_PLAYER_KEYS
        assert paper["answer_key"] == POLICY_GETS_RIGHT_ANSWER_KEY
        assert list(paper["answer_key"]) == ANSWER_KEY_KEYS
        assert_innocent_essay(shown_to_player, day)
        student = shown_to_player["student"]
        assert shown_to_player["student_id"] == BACKGROUND_ROSTER[student]


def assert_innocent_essay(shown_to_player, day):
    submitted = datetime.fromisoformat(shown_to_player["submitted"])
    word_limit = WORD_LIMITS[shown_to_player["course"]]

    assert shown_to_player["kind"] == "essay"
    assert shown_to_player["is_staff"] is False
    assert shown_to_player["submitted"] == submitted.isoformat()
    assert submitted <= DEADLINES[day]
    assert MINIMUM_WORD_COUNT <= shown_to_player["word_count"] <= word_limit
    assert len(shown_to_player["excerpt"].split()) >= MINIMUM_EXCERPT_WORDS
    assert shown_to_player["detector_score"] is None
    assert shown_to_player["references"] == []


@pytest.mark.parametrize("seed", SEEDS)
def test_roster_typo_paper_is_referred_for_a_swapped_id(content, seed):
    batch = generate_batch(1, seed, [], content)
    [paper] = find_papers(batch, ROSTER_TYPO_GRIEVANCE)
    shown_to_player = paper["shown_to_player"]
    student = shown_to_player["student"]

    assert paper["answer_key"]["policy_says"] == {
        "decision": "referred",
        "reason": "not_on_roster",
    }
    assert paper["answer_key"]["deserves_referral"] is False
    assert paper["answer_key"]["really_ai_written"] is False
    assert shown_to_player["student_id"] == MISTYPED_STUDENT_IDS[student]
    assert_innocent_essay(shown_to_player, 1)


def test_generated_papers_avoid_a_course_with_no_assignment_that_day(content):
    courses = set()
    for seed in SEEDS:
        batch = generate_batch(0, seed, [], content)
        papers = find_papers(batch, POLICY_GETS_RIGHT_GRIEVANCE)
        courses.update(paper["shown_to_player"]["course"] for paper in papers)

    assert courses == {"DBS 210", "SWE 330"}


@pytest.mark.parametrize("day", [2, 5])
def test_day_not_in_the_week_gives_no_batch(content, day):
    assert generate_batch(day, SEED, [], content) is None


def test_batch_carries_the_days_memo(content):
    batch = generate_batch(0, SEED, [], content)

    assert batch["day"] == 0
    assert batch["memo"] == (
        "From the Office of the Dean.\nYour job is to enforce the policy."
    )


def test_rules_context_gives_deadlines_as_iso_strings(content):
    context = build_rules_context(content, 1)

    assert context["day"] == 1
    assert context["courses"]["HCI 120"]["assignments"] == [
        {"day": 1, "deadline": "2026-12-07T23:59:00"}
    ]
    assert context["roster"] == {"Dana Okafor": "S-41377", **BACKGROUND_ROSTER}
    assert context["phrases"] == content["phrases"].phrases


def test_rules_context_refers_a_late_paper(content):
    late_paper = {**DANA_DAY_1["shown_to_player"], "submitted": "2026-12-07T00:30:00"}

    policy_says = work_out_policy(
        late_paper, ["on_time"], build_rules_context(content, 0)
    )

    assert policy_says == {"decision": "referred", "reason": "late"}
