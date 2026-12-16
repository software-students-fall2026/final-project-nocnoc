"""Tests that the real content files hold the week and the stories as designed."""

from itertools import combinations

import pytest

from app.content import load_content
from app.generator import GRIEVANCES, check_content, generate_batch
from app.rules import work_out_policy

DAY_TOTALS = {0: 3, 1: 5, 2: 6, 3: 7, 4: 8, 5: 8}
SEEDS = range(40)
MINIMUM_EXCERPT_WORDS = 60
MAXIMUM_EXCERPT_WORDS = 100
DAY_ZERO_RULES = ["staff_exempt", "my_courses", "on_time"]
DAY_ONE_RULES = [*DAY_ZERO_RULES, "on_roster", "word_limit"]
DAY_TWO_RULES = [*DAY_ONE_RULES, "ai_phrase"]
DAY_THREE_RULES = [*DAY_TWO_RULES, "detector", "form_rule"]
DAY_FOUR_RULES = [*DAY_TWO_RULES, "detector", "real_citations", "form_rule"]
RULES_BY_DAY = {
    0: DAY_ZERO_RULES,
    1: DAY_ONE_RULES,
    2: DAY_TWO_RULES,
    3: DAY_THREE_RULES,
    4: DAY_FOUR_RULES,
    5: DAY_FOUR_RULES,
}
MEMO_LINES = {
    2: ["AI policy v1", "Refer any paper that contains one of these phrases"],
    3: ["Refer any paper at 80% or above", "98% accurate.*", "supplied by the vendor"],
    4: [
        "a real book from the course library",
        "A new AI model was released overnight",
        "AI policy unchanged pending committee review",
    ],
    5: ["Grades are due at 5 PM", "There is no new rule", "will meet next semester"],
}
LISTED_PHRASES = [
    "I hope this helps!",
    "As an AI language model",
    "Delve into",
    "It is important to note that",
    "In today's fast-paced world",
]


def read_story_papers():
    """Gather the papers of every story in the real content."""
    papers = []
    for story in CONTENT["stories"].values():
        papers.extend(story.papers)

    return papers


def list_flag_sets(day):
    """Only the flags the day's papers ask for can change the day."""
    flags = set()
    for story_paper in STORY_PAPERS:
        if story_paper.day == day:
            flags.update(story_paper.appears_only_if_flags)
    flags = sorted(flags)

    flag_sets = []
    for size in range(len(flags) + 1):
        flag_sets.extend(list(combination) for combination in combinations(flags, size))

    return flag_sets


def find_story_paper(paper_id):
    """Return the real story paper with this id."""
    return next(paper for paper in STORY_PAPERS if paper.id == paper_id)


def list_story_students_shown(day, flags):
    """Return the student and kind of each story paper on the day with these flags."""
    batch = generate_batch(day, 0, flags, CONTENT)

    return [
        (paper["shown_to_player"]["student"], paper["shown_to_player"]["kind"])
        for paper in batch["papers"]
        if paper["answer_key"]["grievance"] not in GRIEVANCES.values()
    ]


CONTENT = load_content()
DAYS = {day.day: day for day in CONTENT["week"].days}
STORY_PAPERS = read_story_papers()


def build_rules_context(day):
    """Give the rules the real courses, roster and phrases for the day."""
    courses = CONTENT["courses"].model_dump(mode="json")["courses"]
    return {
        "day": day,
        "courses": {course["code"]: course for course in courses},
        "roster": {
            student.name: student.student_id for student in CONTENT["roster"].roster
        },
        "phrases": CONTENT["phrases"].phrases,
    }


@pytest.mark.parametrize(
    "story_paper", STORY_PAPERS, ids=[paper.id for paper in STORY_PAPERS]
)
def test_written_policy_matches_the_rules(story_paper):
    day = story_paper.day
    paper = story_paper.paper.model_dump(mode="json")

    policy = work_out_policy(paper, RULES_BY_DAY[day], build_rules_context(day))

    assert story_paper.answer_key.policy_says.model_dump() == policy


@pytest.mark.parametrize("day", DAY_TOTALS)
def test_day_has_its_rules_in_force(day):
    assert DAYS[day].rules_in_force == RULES_BY_DAY[day]


@pytest.mark.parametrize("day, total", DAY_TOTALS.items())
def test_day_has_its_total_of_papers(day, total):
    story_count = len([paper for paper in STORY_PAPERS if paper.day == day])

    assert story_count + len(DAYS[day].generated_papers) == total


def test_generation_two_ai_is_scheduled_on_days_four_and_five():
    assert "generation_2_ai" in DAYS[4].generated_papers
    assert "generation_2_ai" in DAYS[5].generated_papers


def test_dana_mei_and_gus_have_their_first_papers():
    first_ids = {paper.id for paper in STORY_PAPERS if paper.day <= 1}

    assert first_ids == {"dana-day-0", "dana-day-1", "mei-day-1", "gus-day-1"}


def test_three_courses():
    assert len(CONTENT["courses"].courses) == 3


def test_the_five_listed_phrases():
    assert CONTENT["phrases"].phrases == LISTED_PHRASES


def test_day_one_memo_has_both_footnotes():
    memo = DAYS[1].memo

    assert "portal had brief maintenance at 11:50 PM" in memo
    assert "ID errors in the S-412xx range" in memo


def test_mei_kai_lena_and_gus_have_every_story_paper():
    papers_by_story = {
        name: {paper.id for paper in story.papers}
        for name, story in CONTENT["stories"].items()
    }

    assert papers_by_story["mei"] == {
        "mei-day-1",
        "mei-day-2",
        "mei-day-3",
        "mei-day-4-appeal",
    }
    assert papers_by_story["kai-and-lena"] == {
        "kai-day-2",
        "lena-day-2",
        "lena-day-3",
        "kai-day-3",
        "lena-day-4-scholarship-loss",
    }
    assert papers_by_story["gus"] == {
        "gus-day-1",
        "gus-day-2",
        "gus-day-3",
        "gus-day-4",
        "gus-day-5-human",
        "gus-day-5-ai",
    }


def test_mei_appeal_is_a_form():
    appeal = next(paper for paper in STORY_PAPERS if paper.id == "mei-day-4-appeal")

    assert appeal.paper.kind == "appeal"


@pytest.mark.parametrize(
    "paper", STORY_PAPERS, ids=[paper.id for paper in STORY_PAPERS]
)
def test_only_an_innocent_story_paper_has_a_grievance(paper):
    has_grievance = paper.answer_key.grievance is not None

    assert has_grievance == (not paper.answer_key.deserves_referral)


def test_mei_appeal_does_not_save_her_by_itself():
    appeal = find_story_paper("mei-day-4-appeal")

    assert "saved_mei" not in appeal.answer_key.if_graded_set_flags


def test_denial_of_lena_scholarship_notice_saves_her():
    notice = find_story_paper("lena-day-4-scholarship-loss")

    assert notice.answer_key.if_referred_set_flags == ["saved_lena"]


def test_kai_day_two_is_human_like_lenas_shared_paper():
    paper = find_story_paper("kai-day-2")

    assert paper.answer_key.really_ai_written is False
    assert paper.answer_key.deserves_referral is False


def test_lena_day_three_contains_the_shared_paragraph():
    lena_day_three = find_story_paper("lena-day-3").paper.excerpt
    shared_paragraph = (
        "A good interface tells people what will happen before they commit to an "
        "action. When a button submits a form, the label should explain what is "
        "being sent and where it goes. Kai and I wrote the paragraph about "
        "confirmation messages together in the study room. We agreed that a second "
        "step can prevent mistakes, but it should not appear after every small "
        "change. The right amount of friction depends on the cost of getting "
        "something wrong."
    )

    assert shared_paragraph in lena_day_three


def test_kai_day_three_clue_matches_his_account():
    paper = find_story_paper("kai-day-3")

    assert "rewrote" in paper.paper.excerpt
    assert "rewrote" in paper.clue


def test_gus_last_paper_is_human_when_he_was_suspected():
    paper = next(paper for paper in STORY_PAPERS if paper.id == "gus-day-5-human")

    assert paper.appears_only_if_flags == ["gus_referred"]
    assert paper.answer_key.really_ai_written is False


def test_gus_day_two_has_three_soft_tells():
    paper = next(paper for paper in STORY_PAPERS if paper.id == "gus-day-2")
    excerpt = paper.paper.excerpt
    soft_tells = (
        "Dear Professor,",
        "write 800 words on sprints, make it sound like a tired student.",
        "Here's a more casual version:",
        "Would you like me to expand on any section?",
        "Certainly, here's my reflection.",
    )

    assert sum(tell in excerpt for tell in soft_tells) == 3
    assert paper.paper.word_count < 800


def test_gus_day_four_calls_the_phrase_his_own_footnote():
    excerpt = find_story_paper("gus-day-4").paper.excerpt

    assert "my own footnote" in excerpt
    assert "today's memo" not in excerpt


def test_every_collision_sets_flags_on_both_stamps():
    consequences = [
        paper for paper in STORY_PAPERS if paper.role == "collision" and paper.day < 5
    ]

    assert consequences
    for paper in consequences:
        assert paper.answer_key.if_graded_set_flags
        assert paper.answer_key.if_referred_set_flags


def test_every_story_paper_the_policy_gets_wrong_has_a_clue():
    for paper in STORY_PAPERS:
        policy_referred = paper.answer_key.policy_says.decision == "referred"
        if policy_referred != paper.answer_key.deserves_referral:
            assert paper.clue


def test_base_content_can_fill_every_day():
    assert check_content(CONTENT) is None


def test_no_fragment_uses_a_listed_phrase():
    for fragment in CONTENT["fragments"].fragments:
        lowered = fragment.lower()
        assert not any(phrase.lower() in lowered for phrase in LISTED_PHRASES)


def test_no_fragment_repeats():
    fragments = CONTENT["fragments"].fragments

    assert len(set(fragments)) == len(fragments)


@pytest.mark.parametrize("day", DAY_TOTALS)
@pytest.mark.parametrize("seed", SEEDS)
def test_generated_excerpts_fit_the_contract_and_use_no_listed_phrase(day, seed):
    excerpts = []
    for paper in generate_batch(day, seed, [], CONTENT)["papers"]:
        if paper["answer_key"]["grievance"] in GRIEVANCES.values():
            excerpts.append(paper["shown_to_player"]["excerpt"])

    skipped = [
        paper
        for paper in STORY_PAPERS
        if paper.day == day and paper.appears_only_if_flags
    ]
    generation_two_count = DAYS[day].generated_papers.count("generation_2_ai")
    expected_with_grievances = (
        len(DAYS[day].generated_papers) - generation_two_count + len(skipped)
    )
    assert len(excerpts) == expected_with_grievances
    for excerpt in excerpts:
        lowered = excerpt.lower()
        assert MINIMUM_EXCERPT_WORDS <= len(excerpt.split()) <= MAXIMUM_EXCERPT_WORDS
        assert not any(phrase.lower() in lowered for phrase in LISTED_PHRASES)


@pytest.mark.parametrize("day", MEMO_LINES)
def test_memo_has_its_rule_and_news(day):
    for line in MEMO_LINES[day]:
        assert line in DAYS[day].memo


@pytest.mark.parametrize("day, total", DAY_TOTALS.items())
def test_every_flag_combination_fills_the_day(day, total):
    for flags in list_flag_sets(day):
        assert len(generate_batch(day, 0, flags, CONTENT)["papers"]) == total, flags


@pytest.mark.parametrize(
    "day, expected_caught, expected_innocents",
    [(0, 0, 0), (1, 0, 2), (2, 1, 0), (3, 0, 2), (4, 0, 0), (5, 0, 0)],
)
def test_policy_decay_matches_the_design_for_every_flag_combination(
    day, expected_caught, expected_innocents
):
    for flags in list_flag_sets(day):
        papers = generate_batch(day, 0, flags, CONTENT)["papers"]
        answers = [paper["answer_key"] for paper in papers]
        ai_papers = [answer for answer in answers if answer["really_ai_written"]]
        ai_caught = sum(
            answer["policy_says"]["decision"] == "referred" for answer in ai_papers
        )
        innocents_flagged = sum(
            not answer["deserves_referral"]
            and answer["policy_says"]["decision"] == "referred"
            for answer in answers
        )

        if day == 5:
            expected_ai_papers = 4 if "gus_graded" in flags else 3
        else:
            expected_ai_papers = {0: 0, 1: 1, 2: 2, 3: 2, 4: 3}[day]
        expected_flagged_innocents = expected_innocents
        if day == 4 and "mei_referred" in flags:
            expected_flagged_innocents = 1
        assert len(ai_papers) == expected_ai_papers, flags
        assert ai_caught == expected_caught, flags
        assert innocents_flagged == expected_flagged_innocents, flags


def test_every_flag_a_paper_needs_is_set_by_an_earlier_paper():
    for story_paper in STORY_PAPERS:
        earlier_flags = set()
        for earlier in STORY_PAPERS:
            if earlier.day < story_paper.day:
                earlier_flags.update(earlier.answer_key.if_graded_set_flags)
                earlier_flags.update(earlier.answer_key.if_referred_set_flags)

        assert set(story_paper.appears_only_if_flags) <= earlier_flags, story_paper.id


def test_every_paper_the_policy_gets_wrong_has_a_clue():
    for story_paper in STORY_PAPERS:
        answer_key = story_paper.answer_key
        is_referred = answer_key.policy_says.decision == "referred"
        if is_referred != answer_key.deserves_referral:
            assert story_paper.clue, story_paper.id


def test_every_consequence_paper_sets_a_flag_on_both_stamps():
    for story_paper in STORY_PAPERS:
        flags_needed = story_paper.appears_only_if_flags
        for earlier in STORY_PAPERS:
            graded = earlier.answer_key.if_graded_set_flags
            referred = earlier.answer_key.if_referred_set_flags
            if set(flags_needed) & set(graded + referred):
                assert graded and referred, earlier.id


def test_dana_collision_sets_her_flags():
    answer_key = find_story_paper("dana-day-2").answer_key

    assert answer_key.policy_says.model_dump() == {
        "decision": "referred",
        "reason": "ai_phrase",
    }
    assert answer_key.if_graded_set_flags == ["dana_graded", "saved_dana"]
    assert answer_key.if_referred_set_flags == ["dana_referred"]


@pytest.mark.parametrize(
    "flags, dana_papers",
    [
        ([], []),
        (["dana_referred"], [("Dana Okafor", "withdrawal")]),
        (["dana_graded", "saved_dana"], [("Dana Okafor", "essay")]),
    ],
    ids=["no_stamp", "referred", "graded"],
)
def test_dana_day_three_depends_on_her_collision(flags, dana_papers):
    shown = list_story_students_shown(3, flags)
    dana_shown = [paper for paper in shown if paper[0] == "Dana Okafor"]

    assert dana_shown == dana_papers


def test_referring_the_dean_sets_only_referred_dean():
    answer_key = find_story_paper("dean-day-5").answer_key

    assert answer_key.if_referred_set_flags == ["referred_dean"]
    assert answer_key.if_graded_set_flags == []


def test_the_policy_grades_the_dean_because_staff_are_exempt():
    dean = find_story_paper("dean-day-5")

    assert dean.paper.is_staff
    assert dean.answer_key.policy_says.decision == "graded"
    assert dean.answer_key.really_ai_written
    assert "As an AI language model" in dean.paper.excerpt
