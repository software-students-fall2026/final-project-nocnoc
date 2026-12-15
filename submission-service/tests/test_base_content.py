import pytest

from app.content import load_content
from app.generator import GRIEVANCES, check_content, generate_batch
from app.rules import work_out_policy

DAY_TOTALS = {0: 3, 1: 5}
SEEDS = range(40)
MINIMUM_EXCERPT_WORDS = 60
MAXIMUM_EXCERPT_WORDS = 100
DAY_ZERO_RULES = ["staff_exempt", "my_courses", "on_time"]
RULES_BY_DAY = {0: DAY_ZERO_RULES, 1: [*DAY_ZERO_RULES, "on_roster", "word_limit"]}
LISTED_PHRASES = [
    "I hope this helps!",
    "As an AI language model",
    "Delve into",
    "It is important to note that",
    "In today's fast-paced world",
]


def read_story_papers():
    papers = []
    for story in CONTENT["stories"].values():
        papers.extend(story.papers)

    return papers


CONTENT = load_content()
DAYS = {day.day: day for day in CONTENT["week"].days}
STORY_PAPERS = read_story_papers()


def build_rules_context(day):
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

    policy = work_out_policy(paper, DAYS[day].rules_in_force, build_rules_context(day))

    assert story_paper.answer_key.policy_says.model_dump() == policy


@pytest.mark.parametrize("day, rules", RULES_BY_DAY.items())
def test_day_has_its_rules_in_force(day, rules):
    assert DAYS[day].rules_in_force == rules


@pytest.mark.parametrize("day, total", DAY_TOTALS.items())
def test_day_has_its_total_of_papers(day, total):
    story_count = len([paper for paper in STORY_PAPERS if paper.day == day])

    assert story_count + len(DAYS[day].generated_papers) == total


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

    assert len(excerpts) == len(DAYS[day].generated_papers)
    for excerpt in excerpts:
        lowered = excerpt.lower()
        assert MINIMUM_EXCERPT_WORDS <= len(excerpt.split()) <= MAXIMUM_EXCERPT_WORDS
        assert not any(phrase.lower() in lowered for phrase in LISTED_PHRASES)
