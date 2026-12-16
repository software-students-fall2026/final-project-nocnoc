"""Tests for loading and checking the content files."""

from datetime import datetime

from pydantic import ValidationError
import pytest
import yaml

from app import create_app
from app.content import find_day, load_content


def write_content(directory, name, content):
    """Write one content file, making any subfolder, and return its path."""
    path = directory / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

    return path


def test_empty_content_directory_is_allowed(tmp_path):
    assert load_content(tmp_path) == {}


def test_missing_content_directory_is_allowed(tmp_path):
    assert load_content(tmp_path / "content") == {}


def test_app_loads_empty_content_at_startup(tmp_path, monkeypatch):
    monkeypatch.setattr("app.content.CONTENT_DIRECTORY", tmp_path)

    app = create_app({"TESTING": True})

    assert app.config["CONTENT"] == {}


def test_loader_validates_present_files(tmp_path):
    write_content(
        tmp_path,
        "week.yaml",
        """days:
  - day: 3
    memo: "AI policy v1.1"
    rules_in_force: [staff_exempt, detector]
    generated_papers: [policy_gets_right]
""",
    )
    write_content(
        tmp_path,
        "courses.yaml",
        """courses:
  - code: DBS 210
    title: Databases
    assignments:
      - day: 1
        deadline: 2026-12-10T23:59:00
    word_limit: 1000
    library: [Database Design]
""",
    )
    write_content(
        tmp_path,
        "roster.yaml",
        """roster:
  - name: Mei Chen
    student_id: S-41402
""",
    )
    write_content(
        tmp_path,
        "phrases.yaml",
        """phrases: ["in today's fast-paced world"]
""",
    )

    content = load_content(tmp_path)

    assert content["week"].days[0].day == 3
    assert content["courses"].courses[0].assignments[0].deadline == datetime(
        2026, 12, 10, 23, 59
    )
    assert content["roster"].roster[0].student_id == "S-41402"
    assert content["phrases"].phrases == ["in today's fast-paced world"]


def test_course_assignment_deadline_requires_a_datetime(tmp_path):
    write_content(
        tmp_path,
        "courses.yaml",
        """courses:
  - code: DBS 210
    title: Databases
    assignments: [{day: 1, deadline: 2026-12-10}]
    word_limit: 1000
    library: [Database Design]
""",
    )

    with pytest.raises(ValidationError):
        load_content(tmp_path)


def test_course_assignment_deadline_rejects_a_quoted_date_without_time(tmp_path):
    write_content(
        tmp_path,
        "courses.yaml",
        """courses:
  - code: DBS 210
    title: Databases
    assignments: [{day: 1, deadline: "2026-12-10"}]
    word_limit: 1000
    library: [Database Design]
""",
    )

    with pytest.raises(ValidationError):
        load_content(tmp_path)


def test_course_assignment_deadline_accepts_a_quoted_datetime(tmp_path):
    write_content(
        tmp_path,
        "courses.yaml",
        """courses:
  - code: DBS 210
    title: Databases
    assignments: [{day: 1, deadline: "2026-12-10T23:59:00"}]
    word_limit: 1000
    library: [Database Design]
""",
    )

    content = load_content(tmp_path)

    assert content["courses"].courses[0].assignments[0].deadline == datetime(
        2026, 12, 10, 23, 59
    )


@pytest.mark.parametrize(
    "deadline",
    ["2026-12-10T23:59:00Z", "2026-12-10T23:59:00-05:00"],
)
def test_course_assignment_deadline_rejects_time_zone(tmp_path, deadline):
    write_content(
        tmp_path,
        "courses.yaml",
        f"""courses:
  - code: DBS 210
    title: Databases
    assignments: [{{day: 1, deadline: "{deadline}"}}]
    word_limit: 1000
    library: [Database Design]
""",
    )

    with pytest.raises(ValidationError, match="deadline must not include a time zone"):
        load_content(tmp_path)


def test_course_requires_at_least_one_assignment(tmp_path):
    write_content(
        tmp_path,
        "courses.yaml",
        "courses: [{code: DBS, title: Databases, assignments: [], "
        "word_limit: 800, library: []}]\n",
    )

    with pytest.raises(ValidationError):
        load_content(tmp_path)


def test_course_rejects_duplicate_assignment_days(tmp_path):
    write_content(
        tmp_path,
        "courses.yaml",
        """courses:
  - code: DBS
    title: Databases
    assignments:
      - {day: 1, deadline: 2026-12-07T23:59:00}
      - {day: 1, deadline: 2026-12-07T20:00:00}
    word_limit: 800
    library: []
""",
    )

    with pytest.raises(ValidationError, match="assignment days must be unique"):
        load_content(tmp_path)


@pytest.mark.parametrize(
    "second_student, message",
    [
        ("{name: Mei Chen, student_id: S-41239}", "roster names must be unique"),
        ("{name: Tom Reyes, student_id: S-41402}", "roster student IDs must be unique"),
    ],
    ids=["same_name", "same_student_id"],
)
def test_roster_rejects_a_repeated_student(tmp_path, second_student, message):
    roster_yaml = (
        f"roster:\n  - {{name: Mei Chen, student_id: S-41402}}\n  - {second_student}\n"
    )
    write_content(tmp_path, "roster.yaml", roster_yaml)

    with pytest.raises(ValidationError, match=message):
        load_content(tmp_path)


def test_fragments_reject_a_repeated_sentence(tmp_path):
    sentence = "I read the chapter twice."
    fragments_yaml = f"fragments:\n  - {sentence}\n  - {sentence}\n"
    write_content(tmp_path, "fragments.yaml", fragments_yaml)

    with pytest.raises(ValidationError, match="fragments must be unique"):
        load_content(tmp_path)


def test_loader_validates_story_files(tmp_path):
    write_content(
        tmp_path,
        "stories/mei.yaml",
        """story: Mei
student: Mei Chen
papers:
  - id: mei-day-3
    day: 3
    role: collision
    appears_only_if_flags: []
    paper:
      kind: essay
      student: Mei Chen
      student_id: S-41402
      is_staff: false
      course: DBS 210
      submitted: 2026-12-09T16:12:00
      word_count: 588
      detector_score: 91
      excerpt: "Normalization reduces redundancy."
      references: []
    answer_key:
      really_ai_written: false
      deserves_referral: false
      policy_says:
        decision: referred
        reason: detector
      grievance: "Formal English is not a crime."
      if_graded_set_flags: [saved_mei, mei_graded]
      if_referred_set_flags: [mei_referred]
""",
    )

    content = load_content(tmp_path)

    assert content["stories"]["mei"].papers[0].paper.submitted.year == 2026


@pytest.mark.parametrize(
    "submitted",
    ["2026-12-09T16:12:00Z", "2026-12-09T16:12:00-05:00"],
)
def test_story_submission_time_rejects_time_zone(tmp_path, submitted):
    story = """story: Mei
student: Mei Chen
papers:
  - id: mei-day-3
    day: 3
    role: collision
    appears_only_if_flags: []
    paper:
      kind: essay
      student: Mei Chen
      student_id: S-41402
      is_staff: false
      course: DBS 210
      submitted: PLACEHOLDER
      word_count: 588
      detector_score: 91
      excerpt: Normalization reduces redundancy.
      references: []
    answer_key:
      really_ai_written: false
      deserves_referral: false
      policy_says: {decision: graded, reason: null}
      grievance: Formal English is not a crime.
      if_graded_set_flags: []
      if_referred_set_flags: []
""".replace("PLACEHOLDER", f'"{submitted}"')
    write_content(tmp_path, "stories/mei.yaml", story)

    with pytest.raises(ValidationError, match="submitted must not include a time zone"):
        load_content(tmp_path)


def test_invalid_fragments_yaml_stops_startup(tmp_path):
    write_content(tmp_path, "fragments.yaml", "not: [valid\n")

    with pytest.raises(yaml.YAMLError):
        load_content(tmp_path)


def test_fragments_validate_as_a_list_of_sentences(tmp_path):
    write_content(tmp_path, "fragments.yaml", 'fragments: ["A fragment sentence."]\n')

    assert load_content(tmp_path)["fragments"].fragments == ["A fragment sentence."]


def test_fragments_require_at_least_one_sentence(tmp_path):
    write_content(tmp_path, "fragments.yaml", "fragments: []\n")

    with pytest.raises(ValidationError):
        load_content(tmp_path)


def test_fragments_reject_empty_sentences(tmp_path):
    write_content(tmp_path, "fragments.yaml", 'fragments: [""]\n')

    with pytest.raises(ValidationError):
        load_content(tmp_path)


def test_unknown_rule_name_stops_content_loading(tmp_path):
    write_content(
        tmp_path,
        "week.yaml",
        "days: [{day: 1, memo: Memo, rules_in_force: [on_rooster], "
        "generated_papers: []}]\n",
    )

    with pytest.raises(ValidationError):
        load_content(tmp_path)


def test_unknown_generated_paper_slot_stops_content_loading(tmp_path):
    write_content(
        tmp_path,
        "week.yaml",
        "days: [{day: 1, memo: Memo, rules_in_force: [on_roster], "
        "generated_papers: [polcy_gets_right]}]\n",
    )

    with pytest.raises(ValidationError, match="generated_papers"):
        load_content(tmp_path)


def test_find_day_returns_that_day(content):
    week_day = find_day(content, 1)

    assert week_day.day == 1
    assert week_day.generated_papers == ["roster_typo", "policy_gets_right"]


@pytest.mark.parametrize("day", [-1, 2, 5])
def test_find_day_returns_none_for_a_day_not_in_the_week(content, day):
    assert find_day(content, day) is None


def test_find_day_returns_none_without_week_content():
    assert find_day({}, 0) is None


def test_referred_story_policy_requires_a_reason(tmp_path):
    write_content(
        tmp_path,
        "stories/mei.yaml",
        """story: Mei
student: Mei Chen
papers:
  - id: mei-day-3
    day: 3
    role: collision
    appears_only_if_flags: []
    paper:
      kind: essay
      student: Mei Chen
      student_id: S-41402
      is_staff: false
      course: DBS 210
      submitted: 2026-12-09T16:12:00
      word_count: 588
      detector_score: 91
      excerpt: Normalization reduces redundancy.
      references: []
    answer_key:
      really_ai_written: false
      deserves_referral: false
      policy_says: {decision: referred}
      grievance: Formal English is not a crime.
      if_graded_set_flags: []
      if_referred_set_flags: []
""",
    )

    with pytest.raises(ValidationError):
        load_content(tmp_path)


def test_extra_content_field_stops_app_startup(tmp_path, monkeypatch):
    write_content(tmp_path, "phrases.yaml", "phrases: []\nextra: true\n")
    monkeypatch.setattr("app.content.CONTENT_DIRECTORY", tmp_path)

    with pytest.raises(ValidationError):
        create_app({"TESTING": True})


def test_invalid_yaml_stops_app_startup(tmp_path, monkeypatch):
    write_content(tmp_path, "phrases.yaml", "phrases: [\n")
    monkeypatch.setattr("app.content.CONTENT_DIRECTORY", tmp_path)

    with pytest.raises(yaml.YAMLError):
        create_app({"TESTING": True})


def test_unknown_content_file_stops_startup(tmp_path):
    write_content(tmp_path, "unknown.yaml", "unknown: true\n")

    with pytest.raises(ValueError, match="No content schema for unknown.yaml"):
        load_content(tmp_path)


def test_unsupported_nested_content_path_stops_startup(tmp_path):
    write_content(tmp_path, "stories/nested/mei.yaml", "story: Mei\n")

    with pytest.raises(
        ValueError, match="No content schema for stories/nested/mei.yaml"
    ):
        load_content(tmp_path)
