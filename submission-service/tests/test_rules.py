"""Tests for the grading policy and the rulebook."""

import pytest

from app.content import RULE_NAMES, load_content
from app.rules import RULE_TEXTS, build_rulebook, work_out_policy

ALL_RULES = list(RULE_NAMES)
CONTEXT = {
    "day": 1,
    "courses": {
        "DBS 210": {
            "assignments": [{"day": 1, "deadline": "2026-12-07T23:59:00"}],
            "word_limit": 800,
            "library": ["Database Systems, 7th edition"],
        },
        "PSY 110": {
            "assignments": [{"day": 1, "deadline": "2026-12-08T12:00:00"}],
            "word_limit": 1200,
            "library": ["Database Systems, 7th edition"],
        },
    },
    "roster": {"Mei Chen": "S-41402", "Gus Ward": "S-41207"},
    "phrases": ["I hope this helps!", "Delve into"],
}
CLEAN_PAPER = {
    "kind": "essay",
    "student": "Mei Chen",
    "student_id": "S-41402",
    "is_staff": False,
    "course": "DBS 210",
    "submitted": "2026-12-07T16:12:00",
    "word_count": 588,
    "detector_score": 12,
    "excerpt": "Normalization reduces redundancy; however, it can increase joins.",
    "references": ["Database Systems, 7th edition"],
}
GRADED = {"decision": "graded", "reason": None}


def referred(reason):
    """Return what the policy says for a paper it refers for this reason."""
    return {"decision": "referred", "reason": reason}


def policy_for(changes, rules_in_force=None):
    """Run the policy on the clean paper with these changes, all rules by default."""
    paper = {**CLEAN_PAPER, **changes}
    if rules_in_force is None:
        rules_in_force = ALL_RULES
    return work_out_policy(paper, rules_in_force, CONTEXT)


@pytest.mark.parametrize(
    "changes, policy",
    [
        ({"course": "ART 101"}, referred("not_my_course")),
        ({"course": "PSY 110"}, GRADED),
        ({"submitted": "2026-12-08T00:11:00"}, referred("late")),
        ({"submitted": "2026-12-07T23:59:00"}, GRADED),
        ({"student_id": "S-41207"}, referred("not_on_roster")),
        ({"student": "Gus Ward"}, referred("not_on_roster")),
        ({"student": "Gus Ward", "student_id": "S-41207"}, GRADED),
        ({"word_count": 801}, referred("over_limit")),
        ({"word_count": 800}, GRADED),
        ({"excerpt": "Let us delve into joins."}, referred("ai_phrase")),
        ({"excerpt": "Let us delve deeper into joins."}, GRADED),
        ({"detector_score": 80}, referred("detector")),
        ({"detector_score": 79}, GRADED),
        ({"detector_score": None}, GRADED),
        ({"references": ["A Book That Does Not Exist"]}, referred("fake_citation")),
        ({"references": []}, GRADED),
    ],
    ids=[
        "not_my_course",
        "another_of_my_courses",
        "late",
        "on_time_at_deadline",
        "wrong_student_id",
        "student_not_on_roster",
        "another_student_on_roster",
        "over_limit",
        "at_limit",
        "ai_phrase_any_case",
        "phrase_not_quite_listed",
        "detector_at_80",
        "detector_at_79",
        "no_detector_yet",
        "fake_citation",
        "no_references",
    ],
)
def test_each_rule(changes, policy):
    assert policy_for(changes) == policy


def test_clean_paper_is_graded():
    assert policy_for({}) == GRADED


@pytest.mark.parametrize(
    "breaks_two_rules, reason",
    [
        ({"course": "ART 101", "submitted": "2026-12-08T00:11:00"}, "not_my_course"),
        ({"submitted": "2026-12-08T00:11:00", "student_id": "S-41207"}, "late"),
        ({"student_id": "S-41207", "word_count": 801}, "not_on_roster"),
        ({"word_count": 801, "excerpt": "I hope this helps!"}, "over_limit"),
        ({"excerpt": "I hope this helps!", "detector_score": 91}, "ai_phrase"),
        ({"detector_score": 91, "references": ["A Fake Book"]}, "detector"),
    ],
    ids=[
        "my_courses_before_on_time",
        "on_time_before_on_roster",
        "on_roster_before_word_limit",
        "word_limit_before_ai_phrase",
        "ai_phrase_before_detector",
        "detector_before_real_citations",
    ],
)
def test_first_broken_rule_gives_the_reason(breaks_two_rules, reason):
    assert policy_for(breaks_two_rules) == referred(reason)


def test_rule_not_in_force_is_skipped():
    day_one_rules = ["staff_exempt", "my_courses", "on_time", "on_roster", "word_limit"]

    assert policy_for({"detector_score": 91}, day_one_rules) == GRADED


def test_on_time_uses_the_deadline_for_the_context_day():
    context = {
        **CONTEXT,
        "day": 0,
        "courses": {
            **CONTEXT["courses"],
            "DBS 210": {
                **CONTEXT["courses"]["DBS 210"],
                "assignments": [
                    {"day": 0, "deadline": "2026-12-06T23:59:00"},
                    {"day": 1, "deadline": "2026-12-07T23:59:00"},
                ],
            },
        },
    }

    assert work_out_policy(CLEAN_PAPER, ["on_time"], context) == referred("late")


def test_on_time_without_an_assignment_for_the_day_has_no_deadline():
    context = {**CONTEXT, "day": 2}

    assert work_out_policy(CLEAN_PAPER, ["on_time"], context) == GRADED


def test_staff_paper_goes_through_the_rules_without_staff_exempt():
    assert policy_for({"is_staff": True, "detector_score": 91}, ["detector"]) == (
        referred("detector")
    )


def test_form_rule_applies_even_when_not_listed():
    assert policy_for({"kind": "appeal", "detector_score": 91}, []) == (
        referred("detector")
    )


def test_staff_paper_is_always_graded():
    breaks_every_rule = {
        "is_staff": True,
        "student_id": None,
        "course": "ART 101",
        "excerpt": "As I delve into this, I hope this helps!",
        "detector_score": 99,
    }

    assert policy_for(breaks_every_rule) == GRADED


def test_staff_form_is_graded():
    assert (
        policy_for({"is_staff": True, "kind": "appeal", "detector_score": 99}) == GRADED
    )


@pytest.mark.parametrize(
    "changes, policy",
    [
        ({"kind": "withdrawal", "detector_score": 95}, GRADED),
        ({"kind": "scholarship_loss", "detector_score": 95}, GRADED),
        ({"kind": "appeal", "detector_score": 80}, referred("detector")),
        ({"kind": "appeal", "detector_score": 79}, GRADED),
        ({"kind": "appeal", "course": "ART 101", "detector_score": 10}, GRADED),
    ],
    ids=[
        "withdrawal_approved",
        "loss_notice_approved",
        "appeal_at_80_denied",
        "appeal_at_79_approved",
        "form_skips_essay_rules",
    ],
)
def test_form_rule(changes, policy):
    assert policy_for(changes) == policy


def test_every_rule_has_a_text():
    assert set(RULE_TEXTS) == set(RULE_NAMES)


def test_form_rule_text_names_the_scholarship_loss_notice():
    assert RULE_TEXTS["form_rule"] == (
        "Approve withdrawals and scholarship-loss notices. "
        "Deny an appeal with an AI likelihood of 80% or more."
    )


def test_rulebook_lists_rules_in_run_order_whatever_the_week_order(content_dir):
    week_yaml = """days:
  - day: 1
    memo: "Shuffled."
    rules_in_force: [word_limit, staff_exempt, on_roster, my_courses, on_time]
    generated_papers: []
"""
    (content_dir / "week.yaml").write_text(week_yaml, encoding="utf-8")

    rulebook = build_rulebook(1, load_content(content_dir))

    names = [rule["name"] for rule in rulebook["rules"]]
    assert names == ["staff_exempt", "my_courses", "on_time", "on_roster", "word_limit"]
