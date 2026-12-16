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
DANA = {
    "flag": "dana_referred",
    "if_flagged": "Dana left school to work full-time.",
    "otherwise": "Dana passed, barely, honestly.",
}
MEI = {
    "flag": "mei_referred",
    "if_flagged": "Mei transferred to another university.",
    "otherwise": "Mei finished top of the class. She still writes formally.",
}
GUS = {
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
    return len([flag for flag in flags if flag.startswith(SAVED_PREFIX)])


def write_epilogues(flags):
    return [
        write_epilogue(DANA, flags),
        write_epilogue(MEI, flags),
        write_lena_and_kai_epilogue(flags),
        write_epilogue(GUS, flags),
    ]


def write_epilogue(epilogue, flags):
    if epilogue["flag"] in flags:
        return epilogue["if_flagged"]
    return epilogue["otherwise"]


def write_lena_and_kai_epilogue(flags):
    is_lena_referred = "lena_referred" in flags
    is_kai_referred = "kai_referred" in flags
    if "saved_lena" in flags:
        if is_kai_referred:
            return KAI_REFERRED
        return LENA_SAVED

    if is_lena_referred and is_kai_referred:
        return BOTH_REFERRED

    if is_lena_referred:
        return LENA_REFERRED

    if is_kai_referred:
        return KAI_REFERRED

    return KAI_CONFESSED
