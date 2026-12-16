"""The four endings, and the epilogue line for each student at the end."""

SAVED_PREFIX = "saved_"
STUDENTS_TO_SAVE_FOR_TENURE = 2
# The texts are the game design's "What it shows" lines.
ENDINGS = {
    "whistleblower": {
        "name": "Whistleblower",
        "text": (
            "You are out, but the AI policy is finally rewritten, "
            "with your name in the footnote."
        ),
    },
    "fired": {
        "name": "Fired",
        "text": (
            "From the Office of the Dean. Your services are no longer required. "
            "I hope this helps!"
        ),
    },
    "tenured": {
        "name": "Tenured",
        "text": "You worked the system without letting it work you.",
    },
    "model_employee": {
        "name": "Model employee",
        "text": "The Dean loves you. The epilogues say what it cost.",
    },
}
# One line per student, from the game design's collisions. A student whose
# collision was stamped automatically was graded, so they get the graded line.
# "day" is the day of the student's choice: a run that ended before it has no line.
DANA = {
    "day": 2,
    "flag": "dana_referred",
    "if_flagged": "Dana left school to work full-time.",
    "otherwise": "Dana passed, barely, honestly.",
}
MEI = {
    "day": 3,
    "flag": "mei_referred",
    "if_flagged": "Mei transferred to another university.",
    "otherwise": "Mei finished top of the class. She still writes formally.",
}
GUS = {
    "day": 4,
    "flag": "gus_referred",
    "if_flagged": "Gus is now writing his own essays, badly.",
    "otherwise": "Gus graduated with honors. 5 papers, 0 written by Gus.",
}
BOTH_REFERRED = (
    "Lena lost her scholarship, and a hearing found Kai used AI on her work."
)
LENA_REFERRED = "Lena lost her scholarship. Kai was never caught."
KAI_REFERRED = "A hearing found Kai used AI on Lena's work. Lena kept her scholarship."
KAI_CONFESSED = "Kai confessed to polishing Lena's paragraph with AI. Lena stayed."
LENA_SAVED = "Lena kept her scholarship. Kai was never caught."
LENA_AND_KAI_DAY = 3
# (Lena saved, Lena referred, Kai referred): the line. Grading Lena on Day 3
# saves her and Kai confesses; denying the Day 4 notice saves a referred Lena.
# An automatic stamp sets no flags and counts as graded, so Kai confesses.
LENA_AND_KAI_LINES = {
    (True, False, False): KAI_CONFESSED,
    (True, True, False): LENA_SAVED,
    (True, False, True): KAI_REFERRED,
    (True, True, True): KAI_REFERRED,
    (False, True, True): BOTH_REFERRED,
    (False, True, False): LENA_REFERRED,
    (False, False, True): KAI_REFERRED,
    (False, False, False): KAI_CONFESSED,
}


def choose_ending(run):
    """Check the four endings in the order the game design gives."""
    if "referred_dean" in run["flags"]:
        return "whistleblower"

    if run["patience"] <= 0:
        return "fired"

    is_truthful = run["truth_ledger"] > 0
    has_saved_enough = count_saved_students(run["flags"]) >= STUDENTS_TO_SAVE_FOR_TENURE
    if is_truthful and has_saved_enough:
        return "tenured"

    return "model_employee"


def count_saved_students(flags):
    """Count the students the player saved, from the run's flags."""
    return len([flag for flag in flags if flag.startswith(SAVED_PREFIX)])


def write_epilogues(flags, day):
    """Only the students whose choice came up before the run ended get a line."""
    lines = [
        (DANA["day"], write_epilogue(DANA, flags)),
        (MEI["day"], write_epilogue(MEI, flags)),
        (LENA_AND_KAI_DAY, write_lena_and_kai_epilogue(flags)),
        (GUS["day"], write_epilogue(GUS, flags)),
    ]

    return [line for choice_day, line in lines if choice_day <= day]


def write_epilogue(epilogue, flags):
    """Return the student's referred line if their flag is set, else the other line."""
    if epilogue["flag"] in flags:
        return epilogue["if_flagged"]
    return epilogue["otherwise"]


def write_lena_and_kai_epilogue(flags):
    """Return the one line Lena and Kai share, from who was saved or referred."""
    key = ("saved_lena" in flags, "lena_referred" in flags, "kai_referred" in flags)
    return LENA_AND_KAI_LINES[key]
