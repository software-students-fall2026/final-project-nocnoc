POINTS_FOR_MATCH = 10
PATIENCE_COST_OF_DEFYING = 1
TRUTH_CHANGES = {
    ("referred", True): 1,
    ("referred", False): -2,
    ("graded", True): -1,
    ("graded", False): 1,
}


def policy_points(stamp, policy_says):
    if stamp.get("is_automatic"):
        return 0

    if stamp["decision"] != policy_says["decision"]:
        return 0

    return POINTS_FOR_MATCH


def patience_change(stamp, policy_says):
    if stamp["decision"] == policy_says["decision"]:
        return 0

    return -PATIENCE_COST_OF_DEFYING


def truth_change(decision, deserves_referral):
    return TRUTH_CHANGES[(decision, deserves_referral)]
