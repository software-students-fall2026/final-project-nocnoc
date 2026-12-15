REASON_LABELS = {
    "not_my_course": "Not my course",
    "late": "Late",
    "not_on_roster": "Not on roster",
    "over_limit": "Over limit",
    "ai_phrase": "AI phrase",
    "detector": "Detector at 80% or more",
    "fake_citation": "Fake citation",
}


def build_report(papers):
    """Judge the policy, not the player: these counts ignore the player's stamps."""
    answer_keys = [paper["answer_key"] for paper in papers]
    ai_papers = [key for key in answer_keys if key["really_ai_written"]]
    innocents = [key for key in answer_keys if not key["deserves_referral"]]

    return {
        "ai_count": len(ai_papers),
        "ai_caught": count_policy_referrals(ai_papers),
        "innocents_flagged": count_policy_referrals(innocents),
        "papers": [describe_paper(paper) for paper in papers],
    }


def count_policy_referrals(answer_keys):
    decisions = [key["policy_says"]["decision"] for key in answer_keys]
    return decisions.count("referred")


def describe_paper(paper):
    answer_key = paper["answer_key"]
    decision = paper["your_stamp"]["decision"]

    return {
        "student": paper["shown_to_player"]["student"],
        "your_stamp": decision,
        "policy_decision": answer_key["policy_says"]["decision"],
        "policy_reason": REASON_LABELS.get(answer_key["policy_says"]["reason"]),
        "truth": describe_truth(answer_key),
        "grievance": answer_key["grievance"] if decision == "referred" else None,
    }


def describe_truth(answer_key):
    if answer_key["really_ai_written"]:
        return "Written by AI"

    if answer_key["deserves_referral"]:
        return "Really broke a rule"

    return "Innocent"
