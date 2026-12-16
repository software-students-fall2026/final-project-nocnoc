"""The grading policy: one check per rule, and the rulebook the player reads."""

from datetime import datetime

from .content import RULE_NAMES, find_day

DETECTOR_THRESHOLD = 80
ESSAY = "essay"
APPEAL = "appeal"
RULE_TEXTS = {
    "staff_exempt": "Staff papers are not reviewed.",
    "my_courses": "Review only papers for your own courses.",
    "on_time": "Refer any paper submitted after the course deadline.",
    "on_roster": "Refer any paper from a student who is not on the roster.",
    "word_limit": "Refer any paper over the course word limit.",
    "ai_phrase": "Refer any paper that contains one of the listed AI phrases.",
    "detector": "Refer any paper with an AI likelihood of 80% or more.",
    "real_citations": "Refer any paper that cites a book not in the course library.",
    "form_rule": (
        "Approve withdrawals and scholarship-loss notices. "
        "Deny an appeal with an AI likelihood of 80% or more."
    ),
}


def work_out_policy(paper, rules_in_force, context):
    """Return policy_says: the first broken rule in force gives the reason."""
    if paper["is_staff"] and "staff_exempt" in rules_in_force:
        return decide(None)

    if paper["kind"] != ESSAY:
        return decide(check_form(paper, context))

    for name, check in RULES.items():
        if name not in rules_in_force:
            continue
        reason = check(paper, context)
        if reason:
            return decide(reason)

    return decide(None)


def decide(reason):
    """Turn a referral reason into what the policy says; no reason means graded."""
    if reason is None:
        return {"decision": "graded", "reason": None}

    return {"decision": "referred", "reason": reason}


def check_my_courses(paper, context):
    """Return not_my_course if the paper is for a course the player does not teach."""
    if paper["course"] not in context["courses"]:
        return "not_my_course"
    return None


def check_on_time(paper, context):
    """Compare the paper with its course assignment for the current day."""
    assignments = context["courses"][paper["course"]]["assignments"]
    assignment = next(
        (
            assignment
            for assignment in assignments
            if assignment["day"] == context["day"]
        ),
        None,
    )
    if assignment is None:
        return None

    deadline = assignment["deadline"]
    if datetime.fromisoformat(paper["submitted"]) > datetime.fromisoformat(deadline):
        return "late"
    return None


def check_on_roster(paper, context):
    """Return not_on_roster if the name and student ID do not match the roster."""
    if context["roster"].get(paper["student"]) != paper["student_id"]:
        return "not_on_roster"
    return None


def check_word_limit(paper, context):
    """Return over_limit if the paper is over its course's word limit."""
    if paper["word_count"] > context["courses"][paper["course"]]["word_limit"]:
        return "over_limit"
    return None


def check_ai_phrase(paper, context):
    """Return ai_phrase if the excerpt uses a listed phrase, in any letter case."""
    excerpt = paper["excerpt"].lower()
    if any(phrase.lower() in excerpt for phrase in context["phrases"]):
        return "ai_phrase"
    return None


def check_detector(paper, _context):
    """Return detector for a score at or over the threshold; no score passes."""
    score = paper["detector_score"]
    if score is not None and score >= DETECTOR_THRESHOLD:
        return "detector"
    return None


def check_real_citations(paper, context):
    """Return fake_citation if the paper cites a book not in its course library."""
    library = context["courses"][paper["course"]]["library"]
    if any(reference not in library for reference in paper["references"]):
        return "fake_citation"
    return None


def check_form(paper, context):
    """Approve withdrawals and scholarship-loss notices, deny an appeal at 80%."""
    if paper["kind"] == APPEAL:
        return check_detector(paper, context)
    return None


# Essay rules in the order they run. staff_exempt and form_rule are handled first,
# because each one replaces the rest.
RULES = {
    "my_courses": check_my_courses,
    "on_time": check_on_time,
    "on_roster": check_on_roster,
    "word_limit": check_word_limit,
    "ai_phrase": check_ai_phrase,
    "detector": check_detector,
    "real_citations": check_real_citations,
}


def build_rulebook(day, content):
    """Return the day's rules as the player reads them, in the order they run."""
    week_day = find_day(content, day)
    if week_day is None:
        return None

    names = [name for name in RULE_NAMES if name in week_day.rules_in_force]
    rules = [{"name": name, "text": RULE_TEXTS[name]} for name in names]

    return {"day": day, "rules": rules}
