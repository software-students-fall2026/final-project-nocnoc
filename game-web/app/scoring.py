"""Scoring rules: the policy score, patience and the truth ledger."""

POINTS_FOR_MATCH = 10
PATIENCE_COST_OF_DEFYING = 1
TRUTH_CHANGES = {
    ("referred", True): 1,
    ("referred", False): -2,
    ("graded", True): -1,
    ("graded", False): 1,
}


def policy_points(stamp, policy_says):
    """Give points for a stamp that follows the policy; automatic ones earn none."""
    if stamp.get("is_automatic"):
        return 0

    if stamp["decision"] != policy_says["decision"]:
        return 0

    return POINTS_FOR_MATCH


def patience_change(stamp, policy_says):
    """Return the change in patience: a loss if the stamp defies the policy, else 0."""
    if stamp["decision"] == policy_says["decision"]:
        return 0

    return -PATIENCE_COST_OF_DEFYING


def truth_change(decision, deserves_referral):
    """Return how a decision moves the truth ledger; a wrong referral costs most."""
    return TRUTH_CHANGES[(decision, deserves_referral)]
