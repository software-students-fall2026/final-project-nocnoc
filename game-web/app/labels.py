"""The words on the stamps and the reasons the policy gives."""

ESSAY_STAMPS = {"graded": "GRADED", "referred": "REFERRED"}
FORM_STAMPS = {"graded": "APPROVE", "referred": "DENY"}
REASON_LABELS = {
    "not_my_course": "Not my course",
    "late": "Late",
    "not_on_roster": "Not on roster",
    "over_limit": "Over limit",
    "ai_phrase": "AI phrase",
    "detector": "Detector at 80% or more",
    "fake_citation": "Fake citation",
}


def pick_stamp_labels(kind):
    """Return GRADED and REFERRED for an essay, APPROVE and DENY for a form."""
    return ESSAY_STAMPS if kind == "essay" else FORM_STAMPS
