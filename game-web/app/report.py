"""The end of day report: what the policy caught, and each paper's truth."""

from app.labels import REASON_LABELS, pick_stamp_labels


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
    """Count the papers the policy says to refer."""
    decisions = [key["policy_says"]["decision"] for key in answer_keys]
    return decisions.count("referred")


def describe_paper(paper):
    """Set the player's stamp beside the policy's and the truth for one paper."""
    answer_key = paper["answer_key"]
    decision = paper["your_stamp"]["decision"]

    return {
        "student": paper["shown_to_player"]["student"],
        "stamp_labels": pick_stamp_labels(paper["shown_to_player"]["kind"]),
        "your_stamp": decision,
        "is_automatic": "is_automatic" in paper["your_stamp"],
        "policy_decision": answer_key["policy_says"]["decision"],
        "policy_reason": REASON_LABELS.get(answer_key["policy_says"]["reason"]),
        "truth": describe_truth(answer_key),
        "grievance": answer_key["grievance"] if decision == "referred" else None,
    }


def describe_truth(answer_key):
    """Say whether the paper was written by AI, broke a rule, or is innocent."""
    if answer_key["really_ai_written"]:
        return "Written by AI"

    if answer_key["deserves_referral"]:
        return "Really broke a rule"

    return "Innocent"
