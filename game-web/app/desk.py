"""The shift desk: what the player sees of today's papers, and any notice."""

from app.clock import count_seconds_left
from app.labels import REASON_LABELS, pick_stamp_labels
from app.scoring import PATIENCE_COST_OF_DEFYING


def build_desk(run, printed_id, stamped_id):
    """Gather everything the shift page shows: inbox, stamped pile, printout, notice."""
    papers = [show_paper(paper) for paper in run["papers_today"]]
    inbox = [paper for paper in papers if not paper["your_stamp"]]

    return {
        "day": run["day"],
        "patience": run["patience"],
        "policy_score": run["policy_score"],
        "seconds_left": count_seconds_left(run["shift_ends_at"]),
        "inbox": inbox,
        "pile": [paper for paper in papers if paper["your_stamp"]],
        "printed": find_paper(inbox, printed_id),
        "stamped_id": stamped_id,
        "notice": describe_violation(run["papers_today"], stamped_id),
        "rulebook": run["rulebook"],
        "filing_cabinet": [*run["filing_cabinet"], file_day(run)],
    }


def show_paper(paper):
    """Pick what the browser may see. The answer key stays on the server."""
    shown = paper["shown_to_player"]

    return {
        **shown,
        "id": paper["id"],
        "your_stamp": paper["your_stamp"],
        "stamp_labels": pick_stamp_labels(shown["kind"]),
    }


def find_paper(papers, paper_id):
    """Return the paper with this id, or None if no paper has it."""
    for paper in papers:
        if paper["id"] == paper_id:
            return paper

    return None


def file_day(run):
    """Build today's folder for the filing cabinet: the memo and stamped papers."""
    stamped = [paper for paper in run["papers_today"] if paper["your_stamp"]]

    return {
        "day": run["day"],
        "memo": run["memo"],
        "papers": [show_paper(paper) for paper in stamped],
    }


def describe_violation(papers, stamped_id):
    """Say what the policy wanted, and never whether the student was innocent."""
    paper = find_paper(papers, stamped_id)
    if paper is None or not paper["your_stamp"]:
        return None

    policy_says = paper["answer_key"]["policy_says"]
    if paper["your_stamp"]["decision"] == policy_says["decision"]:
        return None

    labels = pick_stamp_labels(paper["shown_to_player"]["kind"])

    return {
        "student": paper["shown_to_player"]["student"],
        "policy_stamp": labels[policy_says["decision"]],
        "policy_reason": REASON_LABELS.get(policy_says["reason"]),
        "patience_cost": PATIENCE_COST_OF_DEFYING,
    }
