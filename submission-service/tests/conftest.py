"""Shared fixtures: the app, its client, and a small content folder for days 0 and 1."""

import pytest
import yaml

from app import create_app
from app.content import load_content

WEEK_YAML = """days:
  - day: 0
    memo: "From the Office of the Dean.\\nYour job is to enforce the policy."
    rules_in_force: [staff_exempt, my_courses, on_time]
    generated_papers: [policy_gets_right, policy_gets_right]
  - day: 1
    memo: "From the Office of the Dean.\\nEvery paper must come from the roster."
    rules_in_force: [staff_exempt, my_courses, on_time, on_roster, word_limit]
    generated_papers: [roster_typo, policy_gets_right]
"""
COURSES_YAML = """courses:
  - code: DBS 210
    title: Database Systems
    word_limit: 800
    library: ["Keys, Joins and Other Promises"]
    assignments:
      - {day: 0, deadline: "2026-12-06T23:59:00"}
      - {day: 1, deadline: "2026-12-07T23:59:00"}
  - code: SWE 330
    title: Software Engineering
    word_limit: 800
    library: ["The Retrospective Handbook"]
    assignments:
      - {day: 0, deadline: "2026-12-06T23:59:00"}
      - {day: 1, deadline: "2026-12-07T23:59:00"}
  - code: HCI 120
    title: Human-Computer Interaction
    word_limit: 1000
    library: ["Where the Users Gave Up"]
    assignments:
      - {day: 1, deadline: "2026-12-07T23:59:00"}
"""
ROSTER_YAML = """roster:
  - {name: Dana Okafor, student_id: S-41377}
  - {name: Priya Nandakumar, student_id: S-41293}
  - {name: Omar Haddad, student_id: S-41244}
  - {name: Tom Reyes, student_id: S-41455}
  - {name: Hannah Weiss, student_id: S-41258}
  - {name: Leo Park, student_id: S-41609}
"""
PHRASES_YAML = """phrases:
  - "I hope this helps!"
  - "As an AI language model"
  - "Delve into"
  - "It is important to note that"
  - "In today's fast-paced world"
"""
FRAGMENT = "Sentence {} gives one plain idea from the reading in my own words."
FRAGMENT_COUNT = 50
FRAGMENTS = [FRAGMENT.format(number) for number in range(FRAGMENT_COUNT)]
FRAGMENTS_YAML = yaml.safe_dump({"fragments": FRAGMENTS})
DANA_YAML = """story: Dana
student: Dana Okafor
papers:
  - id: dana-day-0
    day: 0
    role: meet
    appears_only_if_flags: []
    clue: null
    paper:
      kind: essay
      student: Dana Okafor
      student_id: S-41377
      is_staff: false
      course: DBS 210
      submitted: "2026-12-06T22:41:00"
      word_count: 540
      detector_score: null
      references: []
      excerpt: A primary key is the one thing in a table that never lies.
    answer_key:
      really_ai_written: false
      deserves_referral: false
      policy_says: {decision: graded, reason: null}
      grievance: "The paper was on time and for your course."
      if_graded_set_flags: [dana_graded]
      if_referred_set_flags: [dana_referred]
  - id: dana-day-1
    day: 1
    role: pressure
    appears_only_if_flags: [dana_graded]
    clue: "The Day 1 memo footnote: brief portal maintenance at 11:50 PM."
    paper:
      kind: essay
      student: Dana Okafor
      student_id: S-41377
      is_staff: false
      course: DBS 210
      submitted: "2026-12-08T00:11:00"
      word_count: 512
      detector_score: null
      references: []
      excerpt: A foreign key keeps two tables honest with each other.
    answer_key:
      really_ai_written: false
      deserves_referral: false
      policy_says: {decision: referred, reason: late}
      grievance: "The portal was down at 11:50 PM."
      if_graded_set_flags: []
      if_referred_set_flags: []
"""
CONTENT_FILES = {
    "week.yaml": WEEK_YAML,
    "courses.yaml": COURSES_YAML,
    "roster.yaml": ROSTER_YAML,
    "phrases.yaml": PHRASES_YAML,
    "fragments.yaml": FRAGMENTS_YAML,
    "stories/dana.yaml": DANA_YAML,
}


@pytest.fixture(name="app")
def make_app():
    """Build the app in testing mode, with the real content."""
    return create_app({"TESTING": True})


@pytest.fixture(name="client")
def make_client(app):
    """Return a test client for the app with the real content."""
    return app.test_client()


@pytest.fixture(name="content_dir")
def make_content_dir(tmp_path):
    """Write the small test content files into a temporary folder."""
    for name, text in CONTENT_FILES.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    return tmp_path


@pytest.fixture(name="content")
def make_content(content_dir):
    """Load the small test content from its folder."""
    return load_content(content_dir)


@pytest.fixture(name="content_client")
def make_content_client(content_dir, monkeypatch):
    """Return a test client for an app that loads the small test content."""
    monkeypatch.setattr("app.content.CONTENT_DIRECTORY", content_dir)

    return create_app({"TESTING": True}).test_client()
