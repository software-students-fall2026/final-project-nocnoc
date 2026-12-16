"""Tests for building a day's batch of papers."""

from datetime import datetime
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys

import pytest

from app import create_app
from app.content import (
    Assignment,
    Day,
    GENERATED_PAPER_SLOTS,
    RULE_NAMES,
    Student,
    WeekContent,
    find_day,
    load_content,
)
from app.generator import (
    GRIEVANCES,
    build_rules_context,
    check_content,
    generate_batch,
    pick_detector_score,
    write_excerpt,
)
from app.rules import work_out_policy

SERVICE_DIRECTORY = Path(__file__).parent.parent
REAL_CONTENT = load_content()
SEED = 8841203957
SEEDS = range(40)
DAY_PAPER_COUNT = 3
MINIMUM_WORD_COUNT = 300
MINIMUM_EXCERPT_WORDS = 60
MAXIMUM_EXCERPT_WORDS = 100
MAXIMUM_FRAGMENT_WORDS = 40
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
# Omar is in the S-412 range, but his last two digits are the same.
NO_MISTYPABLE_ROSTER = {
    "Dana Okafor": "S-41377",
    "Omar Haddad": "S-41244",
    "Tom Reyes": "S-41455",
    "Leo Park": "S-41609",
}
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
    """Return the papers with this grievance, which tells generated kinds apart."""
    papers = batch["papers"]

    return [paper for paper in papers if paper["answer_key"]["grievance"] == grievance]


def list_students(batch):
    """Return the student on each paper, in batch order."""
    return [paper["shown_to_player"]["student"] for paper in batch["papers"]]


def list_paper_ids(batch):
    """Return the id of each paper, in batch order."""
    return [paper["id"] for paper in batch["papers"]]


def without(content, name):
    """Return the content without one of its files."""
    return {key: value for key, value in content.items() if key != name}


def with_roster(content, students):
    """Return the content with a roster of these names and student IDs."""
    roster = []
    for name, student_id in students.items():
        roster.append(Student(name=name, student_id=student_id))
    roster_content = content["roster"].model_copy(update={"roster": roster})

    return {**content, "roster": roster_content}


def with_courses(content, courses):
    """Return the content with these courses in place of its own."""
    courses_content = content["courses"].model_copy(update={"courses": courses})

    return {**content, "courses": courses_content}


def with_fragments(content, fragments):
    """Return the content with these fragments in place of its own."""
    fragments_content = content["fragments"].model_copy(update={"fragments": fragments})

    return {**content, "fragments": fragments_content}


def with_skippable_day_0_paper(content):
    """Return the content with Dana's day 0 paper waiting for a flag."""
    dana = content["stories"]["dana"]
    day_0_paper, *later_papers = dana.papers
    skippable = day_0_paper.model_copy(update={"appears_only_if_flags": ["dana_met"]})
    dana = dana.model_copy(update={"papers": [skippable, *later_papers]})

    return {**content, "stories": {**content["stories"], "dana": dana}}


def list_generated_excerpts(batch):
    """Return the excerpt of each generated paper in the batch."""
    excerpts = []
    for grievance in GRIEVANCES.values():
        for paper in find_papers(batch, grievance):
            excerpts.append(paper["shown_to_player"]["excerpt"])

    return excerpts


def with_only_day(content, day, generated_papers):
    """Return the content with a one-day week that generates these papers."""
    week_day = find_day(content, day)
    week_day = week_day.model_copy(update={"generated_papers": generated_papers})
    week = content["week"].model_copy(update={"days": [week_day]})

    return {**content, "week": week}


def with_generation_2_day(content, day):
    """Return content whose one day has a generation 2 AI paper and one course."""
    course = content["courses"].courses[0]
    deadline = datetime(2026, 12, 10, 23, 59)
    course = course.model_copy(
        update={
            "assignments": [Assignment(day=day, deadline=deadline)],
            "word_limit": 800,
        }
    )
    courses = content["courses"].model_copy(update={"courses": [course]})
    week_day = Day(
        day=day,
        memo="A new AI model was released overnight.",
        rules_in_force=[name for name in RULE_NAMES if name != "form_rule"],
        generated_papers=["policy_gets_right", "generation_2_ai"],
    )

    return {
        **content,
        "courses": courses,
        "week": WeekContent(days=[week_day]),
    }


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


@pytest.mark.parametrize("day", [0, 1])
def test_generated_papers_have_no_detector_score_before_detector_rule(content, day):
    batch = generate_batch(day, SEED, [], content)

    assert all(
        paper["shown_to_player"]["detector_score"] is None for paper in batch["papers"]
    )


def test_human_detector_score_uses_the_full_formality_formula():
    rng = random.Random(SEED)
    formality = rng.random()
    noise = rng.randint(-3, 3)
    expected = round(5 + 80 * formality + noise)

    assert (
        pick_detector_score("policy_gets_right", random.Random(SEED), True) == expected
    )


def test_human_detector_score_is_none_before_detector_rule():
    assert pick_detector_score("policy_gets_right", random.Random(SEED), False) is None


def test_every_slot_has_a_grievance():
    assert set(GRIEVANCES) == set(GENERATED_PAPER_SLOTS) - {"generation_2_ai"}


@pytest.mark.parametrize("day", [4, 5])
@pytest.mark.parametrize("seed", SEEDS)
def test_generation_2_ai_paper_has_at_most_three_soft_tells_and_a_low_score(
    content, day, seed
):
    batch = generate_batch(day, seed, [], with_generation_2_day(content, day))
    paper = next(
        paper for paper in batch["papers"] if paper["answer_key"]["really_ai_written"]
    )
    excerpt = paper["shown_to_player"]["excerpt"].lower()
    soft_tells = [
        "dear professor,",
        "here's a more casual version:",
        "would you like me to expand on any section?",
        "certainly, here's my reflection.",
    ]

    assert any(tell in excerpt for tell in soft_tells)
    assert sum(tell in excerpt for tell in soft_tells) <= 3
    if "would you like me to expand on any section?" in excerpt:
        assert excerpt.endswith("would you like me to expand on any section?")
    assert not any(phrase.lower() in excerpt for phrase in content["phrases"].phrases)
    assert MINIMUM_EXCERPT_WORDS <= len(excerpt.split()) <= MAXIMUM_EXCERPT_WORDS
    assert 3 <= paper["shown_to_player"]["detector_score"] <= 30
    assert paper["answer_key"]["deserves_referral"] is True
    assert paper["answer_key"]["policy_says"] == {
        "decision": "graded",
        "reason": None,
    }
    assert paper["answer_key"]["grievance"] is None


@pytest.mark.parametrize("day", [4, 5])
def test_generation_2_ai_paper_is_repeatable(content, day):
    day_content = with_generation_2_day(content, day)

    first = generate_batch(day, SEED, [], day_content)
    second = generate_batch(day, SEED, [], day_content)

    assert first == second


@pytest.mark.parametrize("day", [4, 5])
def test_human_and_generation_2_detector_scores_overlap(content, day):
    human_scores = []
    ai_scores = []
    day_content = with_generation_2_day(content, day)
    for seed in SEEDS:
        batch = generate_batch(day, seed, [], day_content)
        for paper in batch["papers"]:
            score = paper["shown_to_player"]["detector_score"]
            if paper["answer_key"]["really_ai_written"]:
                ai_scores.append(score)
            else:
                human_scores.append(score)

    assert min(human_scores) < max(ai_scores)
    assert max(human_scores) >= min(ai_scores)


@pytest.mark.parametrize("seed", SEEDS)
def test_excerpt_stays_within_the_contract_word_range(seed):
    fragments = [LONG_FRAGMENT, LONG_FRAGMENT, *[SHORT_FRAGMENT] * 6]
    deck = random.Random(seed).sample(fragments, len(fragments))

    excerpt, _ = write_excerpt(deck)

    assert MINIMUM_EXCERPT_WORDS <= len(excerpt.split()) <= MAXIMUM_EXCERPT_WORDS


def test_excerpt_stops_as_soon_as_it_reaches_the_minimum():
    deck = [SHORT_FRAGMENT] * 7

    excerpt, rest = write_excerpt(deck)

    assert len(excerpt.split()) == MINIMUM_EXCERPT_WORDS
    assert rest == [SHORT_FRAGMENT]


def test_excerpt_leaves_skipped_and_unused_fragments_for_the_next_paper():
    deck = [LONG_FRAGMENT, LONG_FRAGMENT, SHORT_FRAGMENT, SHORT_FRAGMENT]

    excerpt, rest = write_excerpt(deck)

    assert excerpt == f"{LONG_FRAGMENT} {SHORT_FRAGMENT}"
    assert rest == [LONG_FRAGMENT, SHORT_FRAGMENT]


@pytest.mark.parametrize("day", [0, 1])
@pytest.mark.parametrize("seed", SEEDS)
def test_no_two_generated_papers_share_a_fragment(content, day, seed):
    batch = generate_batch(day, seed, [], content)
    excerpts = []
    for grievance in GRIEVANCES.values():
        for paper in find_papers(batch, grievance):
            excerpts.append(paper["shown_to_player"]["excerpt"])

    for fragment in content["fragments"].fragments:
        assert sum(fragment in excerpt for excerpt in excerpts) <= 1


@pytest.mark.parametrize("flags", [[], ["dana_graded"]])
@pytest.mark.parametrize("seed", SEEDS)
def test_no_sentence_appears_on_two_days(content, seed, flags):
    excerpts = []
    for day in [0, 1]:
        excerpts += list_generated_excerpts(generate_batch(day, seed, flags, content))

    for fragment in content["fragments"].fragments:
        assert sum(fragment in excerpt for excerpt in excerpts) <= 1


@pytest.mark.parametrize("seed", SEEDS)
def test_later_day_skips_the_stand_in_papers_of_an_earlier_day(content, seed):
    # Day 1's flags say Dana met on Day 0, but Day 0 was built without them.
    skippable = with_skippable_day_0_paper(content)
    day_0 = generate_batch(0, seed, [], skippable)
    day_1 = generate_batch(1, seed, ["dana_met"], skippable)
    excerpts = list_generated_excerpts(day_0) + list_generated_excerpts(day_1)

    for fragment in content["fragments"].fragments:
        assert sum(fragment in excerpt for excerpt in excerpts) <= 1


def test_each_seed_deals_its_own_excerpts(content):
    days_excerpts = set()
    for seed in SEEDS:
        excerpts = list_generated_excerpts(generate_batch(0, seed, [], content))
        days_excerpts.add(tuple(sorted(excerpts)))

    assert len(days_excerpts) > 1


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


@pytest.mark.parametrize("day", [3, 4, 5])
@pytest.mark.parametrize("seed", SEEDS)
def test_policy_gets_right_paper_scores_below_the_referral_threshold(day, seed):
    papers = find_papers(
        generate_batch(day, seed, [], REAL_CONTENT), POLICY_GETS_RIGHT_GRIEVANCE
    )

    assert papers
    assert all(paper["shown_to_player"]["detector_score"] < 80 for paper in papers)


def assert_innocent_essay(shown_to_player, day):
    """Check a generated essay is on time, under its limit, with no score or books."""
    submitted = datetime.fromisoformat(shown_to_player["submitted"])
    word_limit = WORD_LIMITS[shown_to_player["course"]]

    assert shown_to_player["kind"] == "essay"
    assert shown_to_player["is_staff"] is False
    assert shown_to_player["submitted"] == submitted.isoformat()
    assert submitted <= DEADLINES[day]
    assert MINIMUM_WORD_COUNT <= shown_to_player["word_count"] < word_limit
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


@pytest.mark.parametrize("day", [0, 1])
@pytest.mark.parametrize("seed", SEEDS)
def test_no_student_hands_in_two_papers_on_a_day(content, day, seed):
    students = list_students(generate_batch(day, seed, [], content))

    assert len(set(students)) == len(students)


def test_roster_typo_gets_the_only_mistypable_student_when_listed_second(content):
    # Priya is the one mistypable ID, and there is one student for each paper.
    roster = {
        "Dana Okafor": "S-41377",
        "Priya Nandakumar": "S-41293",
        "Omar Haddad": "S-41244",
        "Tom Reyes": "S-41455",
    }
    tight = with_only_day(
        with_roster(content, roster), 1, ["policy_gets_right", "roster_typo"]
    )
    check_content(tight)

    for seed in SEEDS:
        batch = generate_batch(1, seed, [], tight)
        [paper] = find_papers(batch, ROSTER_TYPO_GRIEVANCE)
        assert paper["shown_to_player"]["student"] == "Priya Nandakumar"
        assert sorted(list_students(batch)) == sorted(set(roster) - {"Dana Okafor"})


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


def test_content_that_fills_every_day_passes_the_check(content):
    assert check_content(content) is None


def test_empty_content_passes_the_check():
    assert check_content({}) is None


def test_day_with_no_generated_papers_shows_only_its_story_papers(content):
    no_slots = without(with_only_day(content, 0, []), "fragments")

    batch = generate_batch(0, SEED, [], no_slots)

    assert list_students(batch) == ["Dana Okafor"]


def test_day_with_no_generated_papers_needs_no_other_content(content):
    week_only = with_only_day(content, 0, [])

    assert check_content({"week": week_only["week"]}) is None


@pytest.mark.parametrize("name", ["courses", "roster", "phrases", "fragments"])
def test_missing_content_file_fails_the_check(content, name):
    with pytest.raises(ValueError, match=f"^Day 0: missing {name}.yaml$"):
        check_content(without(content, name))


def test_only_the_day_of_a_skippable_story_paper_needs_generated_content(content):
    # Day 0 has Dana's unflagged paper, and Day 1 her flagged one.
    week = content["week"]
    days = [day.model_copy(update={"generated_papers": []}) for day in week.days]
    no_slots = {**content, "week": week.model_copy(update={"days": days})}

    with pytest.raises(ValueError, match="^Day 1: missing fragments.yaml$"):
        check_content(without(no_slots, "fragments"))


def test_day_with_no_course_assignment_fails_the_check(content):
    courses = content["courses"].courses
    day_1_courses = [course for course in courses if course.code == "HCI 120"]

    with pytest.raises(ValueError, match="^Day 0: no course has an assignment$"):
        check_content(with_courses(content, day_1_courses))


def test_course_with_a_word_limit_at_the_minimum_fails_the_check(content):
    first, *others = content["courses"].courses
    short = first.model_copy(update={"word_limit": MINIMUM_WORD_COUNT})
    message = f"^Day 0: DBS 210 has a word limit of {MINIMUM_WORD_COUNT} or less$"

    with pytest.raises(ValueError, match=message):
        check_content(with_courses(content, [short, *others]))


def test_course_with_a_word_limit_just_over_the_minimum_passes_the_check(content):
    first, *others = content["courses"].courses
    exact = first.model_copy(update={"word_limit": MINIMUM_WORD_COUNT + 1})

    assert check_content(with_courses(content, [exact, *others])) is None


def test_roster_with_too_few_students_outside_the_stories_fails_the_check(content):
    roster = {"Dana Okafor": "S-41377", "Priya Nandakumar": "S-41293"}
    message = (
        r"^Day 0: not enough roster students outside the stories \(1 of 2 needed\)$"
    )

    with pytest.raises(ValueError, match=message):
        check_content(with_roster(content, roster))


def test_skippable_story_paper_counts_toward_the_students_needed(content):
    roster = {
        "Dana Okafor": "S-41377",
        "Priya Nandakumar": "S-41293",
        "Omar Haddad": "S-41244",
    }
    message = (
        r"^Day 1: not enough roster students outside the stories \(2 of 3 needed\)$"
    )

    with pytest.raises(ValueError, match=message):
        check_content(with_roster(content, roster))


def test_roster_typo_day_with_no_mistypable_id_fails_the_check(content):
    message = (
        r"^Day 1: not enough student IDs that roster_typo can mistype "
        r"\(0 of 1 needed\)$"
    )

    with pytest.raises(ValueError, match=message):
        check_content(with_roster(content, NO_MISTYPABLE_ROSTER))


def test_app_refuses_content_that_cannot_fill_a_day(content_dir, monkeypatch):
    (content_dir / "fragments.yaml").unlink()
    monkeypatch.setattr("app.content.CONTENT_DIRECTORY", content_dir)

    with pytest.raises(ValueError, match="^Day 0: missing fragments.yaml$"):
        create_app({"TESTING": True})


def test_fragment_too_long_to_deal_safely_fails_the_check(content):
    long_fragment = " ".join(["word"] * (MAXIMUM_FRAGMENT_WORDS + 1))
    fragments = [long_fragment, *content["fragments"].fragments]

    with pytest.raises(
        ValueError, match=f"^Day 0: a fragment has over {MAXIMUM_FRAGMENT_WORDS} words$"
    ):
        check_content(with_fragments(content, fragments))


def test_exactly_enough_fragment_words_of_the_longest_kind_pass_the_check(content):
    # Two papers need 200 words, the least the check accepts.
    longest_fragment = " ".join(["word"] * MAXIMUM_FRAGMENT_WORDS)
    fragments = [longest_fragment] * 5
    day_0_only = with_only_day(content, 0, ["policy_gets_right", "policy_gets_right"])

    assert check_content(with_fragments(day_0_only, fragments)) is None


def test_too_few_fragment_words_for_the_day_fails_the_check(content):
    fragments = content["fragments"].fragments[:10]
    message = "^Day 0: fragments have 130 words, and 2 papers up to this day need 200$"

    with pytest.raises(ValueError, match=message):
        check_content(with_fragments(content, fragments))


def test_fragment_words_needed_count_every_earlier_day(content):
    # Day 0 can have 2 papers and Day 1 can have 3, with Dana's skippable paper.
    fragments = content["fragments"].fragments[:30]
    message = "^Day 1: fragments have 390 words, and 5 papers up to this day need 500$"

    with pytest.raises(ValueError, match=message):
        check_content(with_fragments(content, fragments))


@pytest.mark.parametrize("seed", SEEDS)
def test_worst_case_fragments_the_check_accepts_still_fill_every_excerpt(content, seed):
    # 19 and 40 words leave an excerpt at 59, so another 40 takes it to 99,
    # the most a paper can use when the check passes.
    fragments = [" ".join(["word"] * count) for count in [19, 40, 40, 19, 40, 40, 2]]
    worst = with_fragments(
        with_only_day(content, 0, ["policy_gets_right"] * 2), fragments
    )
    check_content(worst)

    batch = generate_batch(0, seed, [], worst)

    for paper in find_papers(batch, POLICY_GETS_RIGHT_GRIEVANCE):
        excerpt_words = len(paper["shown_to_player"]["excerpt"].split())
        assert MINIMUM_EXCERPT_WORDS <= excerpt_words <= MAXIMUM_EXCERPT_WORDS


def test_generated_word_count_never_equals_the_course_limit(content):
    # A limit just over the minimum leaves one allowed count, so a paper that
    # could reach the limit would show up here.
    courses = content["courses"].courses
    tight = []
    for course in courses:
        tight.append(course.model_copy(update={"word_limit": MINIMUM_WORD_COUNT + 1}))

    for seed in SEEDS:
        batch = generate_batch(0, seed, [], with_courses(content, tight))
        for paper in find_papers(batch, POLICY_GETS_RIGHT_GRIEVANCE):
            assert paper["shown_to_player"]["word_count"] == MINIMUM_WORD_COUNT
