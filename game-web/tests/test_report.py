"""Tests for building the end-of-day report from the stamped papers."""

import pytest

from app.report import build_report


def build_paper(decision="graded", **answer_key):
    """Build a stamped paper whose student is innocent unless answer_key overrides."""
    innocent = {
        "policy_says": {"decision": "graded", "reason": None},
        "deserves_referral": False,
        "really_ai_written": False,
        "grievance": "They wrote 800 words because you asked for 800 words.",
    }
    return {
        "shown_to_player": {"student": "Tom Reyes", "kind": "essay"},
        "answer_key": {**innocent, **answer_key},
        "your_stamp": {"decision": decision},
    }


CAUGHT = {"policy_says": {"decision": "referred", "reason": "ai_phrase"}}
AI = {"deserves_referral": True, "really_ai_written": True, "grievance": None}
RULE_BREAKER = {"deserves_referral": True, "grievance": None}


def test_counts_judge_the_policy_and_not_the_player():
    papers = [
        build_paper("graded", **AI, **CAUGHT),
        build_paper("referred", **AI),
        build_paper("referred", **AI),
        build_paper("graded", **CAUGHT),
        build_paper("referred"),
        build_paper("graded", **RULE_BREAKER, **CAUGHT),
    ]

    report = build_report(papers)

    assert (report["ai_caught"], report["ai_count"]) == (1, 3)
    assert report["innocents_flagged"] == 1


def test_report_tells_the_truth_about_each_paper():
    papers = [build_paper(**AI), build_paper(**RULE_BREAKER), build_paper()]

    truths = [paper["truth"] for paper in build_report(papers)["papers"]]

    assert truths == ["Written by AI", "Really broke a rule", "Innocent"]


def test_report_shows_both_stamps_and_the_reason():
    papers = [build_paper("graded", **CAUGHT), build_paper("referred")]

    caught, passed = build_report(papers)["papers"]

    assert (caught["your_stamp"], caught["policy_decision"]) == ("graded", "referred")
    assert caught["policy_reason"] == "AI phrase"
    assert (passed["your_stamp"], passed["policy_decision"]) == ("referred", "graded")
    assert passed["policy_reason"] is None


def test_only_a_wrongly_referred_student_complains():
    papers = [build_paper("referred"), build_paper(), build_paper("referred", **AI)]

    grievances = [paper["grievance"] for paper in build_report(papers)["papers"]]

    assert grievances == [
        "They wrote 800 words because you asked for 800 words.",
        None,
        None,
    ]


@pytest.mark.parametrize(
    "reason, label",
    [
        ("not_my_course", "Not my course"),
        ("late", "Late"),
        ("not_on_roster", "Not on roster"),
        ("over_limit", "Over limit"),
        ("ai_phrase", "AI phrase"),
        ("detector", "Detector at 80% or more"),
        ("fake_citation", "Fake citation"),
    ],
)
def test_report_names_each_reason_as_the_contract_does(reason, label):
    paper = build_paper(policy_says={"decision": "referred", "reason": reason})

    assert build_report([paper])["papers"][0]["policy_reason"] == label
