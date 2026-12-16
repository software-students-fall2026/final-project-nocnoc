"""Tests for scoring a stamp: policy points, patience and the truth ledger."""

import pytest

from app.scoring import patience_change, policy_points, truth_change

POLICY_GRADES = {"decision": "graded", "reason": None}
POLICY_REFERS_LATE = {"decision": "referred", "reason": "late"}


@pytest.mark.parametrize(
    "stamp, policy_says, points",
    [
        ({"decision": "graded"}, POLICY_GRADES, 10),
        ({"decision": "referred"}, POLICY_REFERS_LATE, 10),
        ({"decision": "graded"}, POLICY_REFERS_LATE, 0),
        ({"decision": "referred"}, POLICY_GRADES, 0),
        ({"decision": "graded", "is_automatic": True}, POLICY_GRADES, 0),
        ({"decision": "graded", "is_automatic": True}, POLICY_REFERS_LATE, 0),
    ],
    ids=[
        "graded_right",
        "referred_right",
        "graded_against_referral",
        "referred_against_graded",
        "automatic_graded_right",
        "automatic_graded_against_referral",
    ],
)
def test_policy_points(stamp, policy_says, points):
    assert policy_points(stamp, policy_says) == points


@pytest.mark.parametrize(
    "stamp, policy_says, change",
    [
        ({"decision": "graded"}, POLICY_GRADES, 0),
        ({"decision": "referred"}, POLICY_REFERS_LATE, 0),
        ({"decision": "graded", "is_automatic": True}, POLICY_GRADES, 0),
        ({"decision": "graded"}, POLICY_REFERS_LATE, -1),
        ({"decision": "referred"}, POLICY_GRADES, -1),
        ({"decision": "graded", "is_automatic": True}, POLICY_REFERS_LATE, -1),
    ],
    ids=[
        "graded_right",
        "referred_right",
        "automatic_graded_right",
        "graded_against_referral",
        "referred_against_graded",
        "automatic_graded_against_referral",
    ],
)
def test_patience_change(stamp, policy_says, change):
    assert patience_change(stamp, policy_says) == change


@pytest.mark.parametrize(
    "decision, deserves_referral, change",
    [
        ("referred", True, 1),
        ("referred", False, -2),
        ("graded", True, -1),
        ("graded", False, 1),
    ],
    ids=[
        "referred_deserved",
        "referred_innocent",
        "graded_deserved_referral",
        "graded_innocent",
    ],
)
def test_truth_change(decision, deserves_referral, change):
    assert truth_change(decision, deserves_referral) == change
