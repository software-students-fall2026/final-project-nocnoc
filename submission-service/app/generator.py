"""The generator that builds a day's batch of papers, the same every time for a seed."""

import random
from datetime import timedelta

from .content import GENERATION_2_AI_SLOT, find_day
from .rules import ESSAY, work_out_policy

PAPER_ID_COUNT = 16**5
EARLIEST_MINUTES_BEFORE_DEADLINE = 30
LATEST_MINUTES_BEFORE_DEADLINE = 2880
MINIMUM_WORD_COUNT = 300
MINIMUM_EXCERPT_WORDS = 60
MAXIMUM_EXCERPT_WORDS = 100
MAXIMUM_FRAGMENT_WORDS = MAXIMUM_EXCERPT_WORDS - MINIMUM_EXCERPT_WORDS
DETECTOR_NOISE = 3
MAXIMUM_POLICY_GETS_RIGHT_SCORE = 79
REPLACEMENT_SLOT = "policy_gets_right"
ROSTER_TYPO_SLOT = "roster_typo"
TYPO_STUDENT_ID_PREFIX = "S-412"
REQUIRED_CONTENT = ("courses", "roster", "phrases", "fragments")
GRIEVANCES = {
    "policy_gets_right": "The paper broke no rule.",
    "roster_typo": (
        "The registrar mistyped the student ID. "
        "The student has been enrolled since September."
    ),
}
SOFT_TELLS = (
    "Dear Professor,",
    "Here's a more casual version:",
    "Would you like me to expand on any section?",
    "Certainly, here's my reflection.",
)
CLOSING_SOFT_TELL = "Would you like me to expand on any section?"


def generate_batch(day, seed, flags, content):
    """Return the day's memo and shuffled papers, or None for a day not in the week."""
    week_day = find_day(content, day)
    if week_day is None:
        return None

    story_papers = list_story_papers(content)
    todays = [story_paper for story_paper in story_papers if story_paper.day == day]
    shown = [story_paper for story_paper in todays if can_appear(story_paper, flags)]
    slots = week_day.generated_papers + [REPLACEMENT_SLOT] * (len(todays) - len(shown))
    rng = random.Random(f"{seed}:{day}")

    shown_papers = [show_story_paper(story_paper) for story_paper in shown]
    generated = build_generated_papers(slots, week_day, content, seed, rng)
    papers = label_papers(shown_papers + generated, rng)

    return {"day": day, "memo": week_day.memo, "papers": papers}


def check_content(content):
    """Raise ValueError, naming the day, if content cannot fill a day."""
    days = content["week"].days if "week" in content else []
    for week_day in days:
        problems = list_fill_problems(week_day, content)
        if problems:
            raise ValueError(f"Day {week_day.day}: {'; '.join(problems)}")


def list_fill_problems(week_day, content):
    """Return why the content cannot fill the day, or an empty list if it can."""
    paper_count = count_possible_generated_papers(week_day, content)
    if not paper_count:
        return []

    missing = [name for name in REQUIRED_CONTENT if name not in content]
    if missing:
        return [f"missing {name}.yaml" for name in missing]

    problems = list_course_problems(content, week_day.day)
    run_paper_count = count_papers_before(week_day, content) + paper_count
    problems += list_fragment_problems(content["fragments"].fragments, run_paper_count)
    problems += list_student_problems(content, paper_count)
    problems += list_typo_problems(week_day, content)

    return problems


def list_course_problems(content, day):
    """Report a day with no open course, or a word limit too low for a paper."""
    open_courses = list_open_courses(content, day)
    if not open_courses:
        return ["no course has an assignment"]

    problems = []
    for course in open_courses:
        if course.word_limit <= MINIMUM_WORD_COUNT:
            problems.append(
                f"{course.code} has a word limit of {MINIMUM_WORD_COUNT} or less"
            )

    return problems


def list_student_problems(content, paper_count):
    """No student hands in two papers on one day, so each paper needs its own."""
    student_count = len(list_background_students(content))
    if student_count >= paper_count:
        return []

    return [
        "not enough roster students outside the stories "
        f"({student_count} of {paper_count} needed)"
    ]


def list_typo_problems(week_day, content):
    """Check there is a mistypable student ID for each roster_typo paper."""
    typo_count = week_day.generated_papers.count(ROSTER_TYPO_SLOT)
    mistypable_count = len(list_mistypable_students(content))
    if mistypable_count >= typo_count:
        return []

    return [
        "not enough student IDs that roster_typo can mistype "
        f"({mistypable_count} of {typo_count} needed)"
    ]


def list_fragment_problems(fragments, paper_count):
    """Short fragments are never skipped, so each excerpt uses fewer than 100 words."""
    problems = []
    if any(len(fragment.split()) > MAXIMUM_FRAGMENT_WORDS for fragment in fragments):
        problems.append(f"a fragment has over {MAXIMUM_FRAGMENT_WORDS} words")
    total_words = len(" ".join(fragments).split())
    needed_words = paper_count * MAXIMUM_EXCERPT_WORDS
    if total_words < needed_words:
        problems.append(
            f"fragments have {total_words} words, and {paper_count} papers up to "
            f"this day need {needed_words}"
        )

    return problems


def count_papers_before(week_day, content):
    """No sentence appears on two days, so a day's fragments must cover earlier days."""
    paper_count = 0
    for earlier_day in content["week"].days:
        if earlier_day.day < week_day.day:
            paper_count += count_possible_generated_papers(earlier_day, content)

    return paper_count


def count_possible_generated_papers(week_day, content):
    """A story paper with flags may be skipped, and a generated paper replaces it."""
    paper_count = len(week_day.generated_papers)
    for story_paper in list_story_papers(content):
        if story_paper.day == week_day.day and story_paper.appears_only_if_flags:
            paper_count += 1

    return paper_count


def build_rules_context(content, day):
    """Gather the courses, roster and phrases the rules check against, as plain data."""
    course_list = content["courses"].courses
    courses = {course.code: course.model_dump(mode="json") for course in course_list}
    roster = {student.name: student.student_id for student in content["roster"].roster}

    return {
        "day": day,
        "courses": courses,
        "roster": roster,
        "phrases": content["phrases"].phrases,
    }


def list_story_papers(content):
    """Gather the papers of every story into one list."""
    story_papers = []
    for story in content.get("stories", {}).values():
        story_papers.extend(story.papers)

    return story_papers


def can_appear(story_paper, flags):
    """Check the run has set every flag the story paper waits for."""
    return all(flag in flags for flag in story_paper.appears_only_if_flags)


def show_story_paper(story_paper):
    """Keep only the paper and its answer key, hiding the clue and story fields."""
    return {
        "shown_to_player": story_paper.paper.model_dump(mode="json"),
        "answer_key": story_paper.answer_key.model_dump(mode="json"),
    }


def build_generated_papers(slots, week_day, content, seed, rng):
    """Build a paper for each slot, each with its own student and excerpt."""
    if not slots:
        return []

    deck = find_unused_fragments(week_day, content, seed)
    excerpts, _ = deal_excerpts(deck, len(slots))
    students = deal_students(slots, content, rng)
    papers = []
    for slot, student, excerpt in zip(slots, students, excerpts):
        writer = {"student": student, "excerpt": excerpt}
        papers.append(build_generated_paper(slot, writer, week_day, content, rng))

    return papers


def build_generated_paper(slot, writer, week_day, content, rng):
    """Pair what the player sees with the answer key the rules work out for it."""
    shown_to_player = build_shown_to_player(slot, writer, content, week_day, rng)
    answer_key = build_answer_key(slot, shown_to_player, week_day, content)

    return {"shown_to_player": shown_to_player, "answer_key": answer_key}


def build_answer_key(slot, shown_to_player, week_day, content):
    """Set the generated paper's truth, grievance and policy result."""
    context = build_rules_context(content, week_day.day)
    policy_says = work_out_policy(shown_to_player, week_day.rules_in_force, context)
    really_ai_written = slot == GENERATION_2_AI_SLOT

    return {
        "policy_says": policy_says,
        "deserves_referral": really_ai_written,
        "really_ai_written": really_ai_written,
        "grievance": GRIEVANCES.get(slot),
        "if_graded_set_flags": [],
        "if_referred_set_flags": [],
    }


def build_shown_to_player(slot, writer, content, week_day, rng):
    """Make up an on-time essay for the slot, with soft tells if an AI wrote it."""
    student = writer["student"]
    day = week_day.day
    course = rng.choice(list_open_courses(content, day))
    excerpt = writer["excerpt"]
    if slot == GENERATION_2_AI_SLOT:
        excerpt = add_soft_tells(excerpt, rng)

    return {
        "kind": ESSAY,
        "student": student.name,
        "student_id": show_student_id(slot, student.student_id),
        "is_staff": False,
        "course": course.code,
        "submitted": pick_submitted(course, day, rng),
        "word_count": pick_word_count(course, rng),
        "detector_score": pick_detector_score(
            slot, rng, "detector" in week_day.rules_in_force
        ),
        "excerpt": excerpt,
        "references": [],
    }


def pick_detector_score(slot, rng, detector_active):
    """Score a human by formality, or a generation 2 AI paper by its model."""
    if not detector_active:
        return None

    if slot == GENERATION_2_AI_SLOT:
        return rng.randint(3, 30)

    formality = rng.random()
    noise = rng.randint(-DETECTOR_NOISE, DETECTOR_NOISE)
    score = round(5 + 80 * formality + noise)
    maximum_score = 100
    if slot == REPLACEMENT_SLOT:
        maximum_score = MAXIMUM_POLICY_GETS_RIGHT_SCORE

    return max(0, min(maximum_score, score))


def add_soft_tells(excerpt, rng):
    """Add up to three soft tells without exceeding the excerpt word limit."""
    tells = rng.sample(SOFT_TELLS, rng.randint(1, 3))
    tell_words = sum(len(tell.split()) for tell in tells)
    body = excerpt.split()[: MAXIMUM_EXCERPT_WORDS - tell_words]
    opening_tells = [tell for tell in tells if tell != CLOSING_SOFT_TELL]
    closing_tells = [tell for tell in tells if tell == CLOSING_SOFT_TELL]

    return " ".join([*opening_tells, *body, *closing_tells])


def deal_students(slots, content, rng):
    """Shuffle once and deal, roster_typo first, so no student hands in two papers."""
    students = list_background_students(content)
    deck = rng.sample(students, len(students))
    mistypable = [student for student in deck if can_mistype(student.student_id)]
    typo_students = mistypable[: slots.count(ROSTER_TYPO_SLOT)]
    other_students = [student for student in deck if student not in typo_students]
    typo_deck = iter(typo_students)
    other_deck = iter(other_students)

    dealt = []
    for slot in slots:
        if slot == ROSTER_TYPO_SLOT:
            dealt.append(next(typo_deck))
        else:
            dealt.append(next(other_deck))

    return dealt


def list_mistypable_students(content):
    """Return the students outside the stories whose ID roster_typo can mistype."""
    students = list_background_students(content)

    return [student for student in students if can_mistype(student.student_id)]


def list_background_students(content):
    """Roster students who appear on no story paper, so no paper impersonates one."""
    story_papers = list_story_papers(content)
    story_students = {story_paper.paper.student for story_paper in story_papers}
    roster = content["roster"].roster

    return [student for student in roster if student.name not in story_students]


def can_mistype(student_id):
    """Check the ID is an S-412xx one whose last two digits differ, so a swap shows."""
    is_in_typo_range = student_id.startswith(TYPO_STUDENT_ID_PREFIX)

    return is_in_typo_range and student_id[-2] != student_id[-1]


def show_student_id(slot, student_id):
    """Swap the last two digits of the ID on a roster_typo paper."""
    if slot != ROSTER_TYPO_SLOT:
        return student_id

    return student_id[:-2] + student_id[-1] + student_id[-2]


def list_open_courses(content, day):
    """Return the courses with an assignment on the day."""
    courses = content["courses"].courses

    return [course for course in courses if find_assignment(course, day) is not None]


def find_assignment(course, day):
    """Return the course's assignment for the day, or None if it has none."""
    for assignment in course.assignments:
        if assignment.day == day:
            return assignment

    return None


def pick_submitted(course, day, rng):
    """Pick a submission time before the day's deadline, so the paper is on time."""
    deadline = find_assignment(course, day).deadline
    minutes_early = rng.randint(
        EARLIEST_MINUTES_BEFORE_DEADLINE, LATEST_MINUTES_BEFORE_DEADLINE
    )

    return (deadline - timedelta(minutes=minutes_early)).isoformat()


def find_unused_fragments(week_day, content, seed):
    """Shuffle once per run and skip what earlier days can use, so days share none."""
    fragments = content["fragments"].fragments
    deck = random.Random(f"{seed}:fragments").sample(fragments, len(fragments))
    _, unused = deal_excerpts(deck, count_papers_before(week_day, content))

    return unused


def deal_excerpts(deck, count):
    """Write excerpts one after another, and return them with the fragments left."""
    excerpts = []
    for _ in range(count):
        excerpt, deck = write_excerpt(deck)
        excerpts.append(excerpt)

    return excerpts, deck


def pick_word_count(course, rng):
    """Stay under the limit: exactly the limit is a soft tell in game-design.md."""
    return rng.randint(MINIMUM_WORD_COUNT, course.word_limit - 1)


def write_excerpt(deck):
    """Return an excerpt of 60 words or more and the fragments left for the next."""
    sentences = []
    skipped = []
    word_count = 0
    for position, fragment in enumerate(deck):
        if word_count >= MINIMUM_EXCERPT_WORDS:
            return " ".join(sentences), skipped + deck[position:]
        fragment_words = len(fragment.split())
        if word_count + fragment_words > MAXIMUM_EXCERPT_WORDS:
            skipped.append(fragment)
            continue
        sentences.append(fragment)
        word_count += fragment_words

    return " ".join(sentences), skipped


def label_papers(papers, rng):
    """Shuffle the papers and give each a random-looking id."""
    shuffled = rng.sample(papers, len(papers))
    numbers = rng.sample(range(PAPER_ID_COUNT), len(papers))
    paper_ids = [f"p{number:05x}" for number in numbers]

    return [{"id": paper_id, **paper} for paper_id, paper in zip(paper_ids, shuffled)]
