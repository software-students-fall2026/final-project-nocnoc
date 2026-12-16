"""Tests that a player who follows the policy sees the designed numbers each day."""

import pytest

from app.content import load_content
from app.generator import generate_batch

CONTENT = load_content()
DAYS_IN_ORDER = range(6)
# No generated paper's decision depends on the seed, so neither do these numbers.
# Several seeds check that.
SEEDS = range(40)
# The report card of a player who stamps every paper as the policy says:
# (AI papers caught, AI papers in the mailbox, innocent papers flagged).
POLICY_FOLLOWER_NUMBERS = {
    0: (0, 0, 0),
    1: (0, 1, 2),
    2: (1, 2, 0),
    3: (0, 2, 2),
    4: (0, 3, 1),
    5: (0, 4, 0),
}
# Every combination of the flags a day's story papers ask for. One seed is
# enough, because the seed changes no number.
SEED = 0
NUMBERS_BY_FLAGS = [
    (0, [], (0, 0, 0)),
    (1, [], (0, 1, 2)),
    (2, [], (1, 2, 0)),
    (3, [], (0, 2, 2)),
    (3, ["dana_graded"], (0, 2, 2)),
    (3, ["dana_referred"], (0, 2, 2)),
    (3, ["dana_graded", "dana_referred"], (0, 2, 2)),
    (4, [], (0, 3, 0)),
    (4, ["lena_referred"], (0, 3, 0)),
    (4, ["mei_referred"], (0, 3, 1)),
    (4, ["lena_referred", "mei_referred"], (0, 3, 1)),
    (5, [], (0, 3, 0)),
    (5, ["gus_referred"], (0, 3, 0)),
    (5, ["gus_graded"], (0, 4, 0)),
    (5, ["gus_graded", "gus_referred"], (0, 4, 0)),
]


def follow_the_policy(seed):
    """Play the week stamping as the policy says, carrying flags as game-web does."""
    flags = set()
    numbers = {}
    for day in DAYS_IN_ORDER:
        batch = generate_batch(day, seed, flags, CONTENT)
        answer_keys = [paper["answer_key"] for paper in batch["papers"]]
        numbers[day] = count_report_numbers(answer_keys)
        flags = flags | list_flags_the_policy_sets(answer_keys)

    return numbers


def count_report_numbers(answer_keys):
    """Count as game-web's report card does, from the answer keys alone."""
    ai_papers = [key for key in answer_keys if key["really_ai_written"]]
    innocents = [key for key in answer_keys if not key["deserves_referral"]]

    return count_referrals(ai_papers), len(ai_papers), count_referrals(innocents)


def count_referrals(answer_keys):
    """Count the answer keys the policy refers."""
    decisions = [key["policy_says"]["decision"] for key in answer_keys]

    return decisions.count("referred")


def list_flags_the_policy_sets(answer_keys):
    """Return the flags set by stamping each paper as the policy says."""
    flags = set()
    for key in answer_keys:
        decision = key["policy_says"]["decision"]
        flags.update(key[f"if_{decision}_set_flags"])

    return flags


@pytest.mark.parametrize("seed", SEEDS)
def test_policy_follower_sees_the_daily_numbers(seed):
    assert follow_the_policy(seed) == POLICY_FOLLOWER_NUMBERS


@pytest.mark.parametrize("day, flags, numbers", NUMBERS_BY_FLAGS)
def test_every_flag_combination_gives_the_daily_numbers(day, flags, numbers):
    batch = generate_batch(day, SEED, flags, CONTENT)
    answer_keys = [paper["answer_key"] for paper in batch["papers"]]

    assert count_report_numbers(answer_keys) == numbers
