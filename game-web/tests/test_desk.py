"""Tests for the desk: the inbox, the printer, stamps, notices and panels."""

import html
import re

import pytest

from tests.run_helpers import (
    BATCH,
    BATCH_URL,
    PAPER_IDS,
    RULES,
    advance,
    answer_with_rulebook,
    change_run,
    find_run,
    stamp,
    stamp_every_paper,
)

NOTICE = "Dean:"
SHOWN = {paper["id"]: paper["shown_to_player"] for paper in BATCH["papers"]}


def open_desk(client, **query):
    """Open the desk with HTML entities decoded, so text reads plainly."""
    return html.unescape(client.get("/run", query_string=query).text)


def print_paper(client, student):
    """Open the desk with the named student's paper in the printer."""
    return open_desk(client, paper=PAPER_IDS[student])


def read_printout(page):
    """Return the printed paper's markup, or None if nothing prints."""
    found = re.search(r"<article[^>]*data-paper.*?</article>", page, re.DOTALL)
    return found and found.group()


def read_panel(page, title):
    """Cut the panel with this title out of the page."""
    start = page.index(f'<span class="title-text">{title}')
    return re.split("</section>|</details>", page[start:])[0]


def read_notice(page):
    """Return the dean's notice on the page, or None if there is none."""
    found = re.search(f"{NOTICE}.*?</div>", page)
    return found and found.group().removesuffix("</div>")


def test_desk_starts_with_every_paper_in_the_inbox(client, run_at_shift):
    page = open_desk(client)

    inbox = read_panel(page, "Inbox (5)")
    assert '<h1 class="screen-name">Day 1</h1>' in page
    for paper in run_at_shift["papers_today"]:
        shown = paper["shown_to_player"]
        link = f'<a href="/run?paper={paper["id"]}"'
        assert link in inbox
        assert f">{shown['student']}, {shown['course']}</a>" in inbox
    assert read_printout(page) is None
    assert "data-stamp-mat" not in page


@pytest.mark.parametrize("student", PAPER_IDS)
def test_printout_shows_the_chosen_paper_only(client, run_at_shift, student):
    page = print_paper(client, student)

    shown = SHOWN[PAPER_IDS[student]]
    printout = read_printout(page)
    assert len(run_at_shift["papers_today"]) == 5
    assert page.count("data-paper") == 1
    assert f"<h2>{student} ({shown['student_id']})</h2>" in printout
    assert "<li>Kind: essay</li>" in printout
    assert f"<li>Course: {shown['course']}</li>" in printout
    assert f"<li>Submitted: {shown['submitted']}</li>" in printout
    assert f"<li>Word count: {shown['word_count']}</li>" in printout
    assert f'<p class="excerpt">{shown["excerpt"]}</p>' in printout
    assert "Detector" not in printout
    assert f'name="paper" value="{PAPER_IDS[student]}"' in page
    assert f'?paper={PAPER_IDS[student]}" aria-current="true"' in page


def test_printout_shows_staff_detector_and_references(app, client, run_at_shift):
    dean = {
        **run_at_shift["papers_today"][0]["shown_to_player"],
        "student": "The Dean",
        "student_id": None,
        "is_staff": True,
        "detector_score": 0,
        "references": ["Joins in Practice"],
    }
    change_run(app, {"papers_today.0.shown_to_player": dean})

    printout = read_printout(print_paper(client, "Gus Halloran"))

    assert "<h2>The Dean (Staff)</h2>" in printout
    assert "<li>Detector: 0%</li>" in printout
    assert "<li>Reference: Joins in Practice</li>" in printout


@pytest.mark.parametrize("paper_id", [PAPER_IDS["Mei Chen"], "p000000", ""])
def test_only_a_paper_still_in_the_inbox_prints(client, run_at_shift, paper_id):
    stamp(client, "Mei Chen", "graded")

    page = open_desk(client, paper=paper_id)

    assert len(run_at_shift["papers_today"]) == 5
    assert read_printout(page) is None
    assert "Pick a paper." in page


def test_stamped_paper_moves_from_the_inbox_to_the_pile(client, run_at_shift):
    stamp(client, "Mei Chen", "referred")
    stamp(client, "Dana Okafor", "graded")

    page = open_desk(client, stamped=PAPER_IDS["Dana Okafor"])

    pile = " ".join(page[page.index('class="pile"') :].split())
    inbox = read_panel(page, "Inbox (3)")
    assert len(run_at_shift["papers_today"]) == 5
    assert "Mei Chen" not in inbox and "Dana Okafor" not in inbox
    assert "Pile (2)" in pile
    assert 'data-decision="referred">REFERRED</strong>' in pile
    assert '<div class="pile-paper" >Mei Chen' in pile
    assert '<div class="pile-paper" data-state="landing">Dana Okafor' in pile


@pytest.mark.parametrize(
    "student, decision, notice",
    [
        ("Dana Okafor", "graded", "Dana Okafor should be REFERRED (Late)."),
        ("Mei Chen", "referred", "Mei Chen should be GRADED."),
        ("Dana Okafor", "referred", None),
        ("Mei Chen", "graded", None),
    ],
)
def test_breaking_the_policy_brings_a_notice_at_once(
    client, run_at_shift, student, decision, notice
):
    response = stamp(client, student, decision)

    page = html.unescape(client.get(response.headers["Location"]).text)

    assert run_at_shift["stage"] == "shift"
    expected = None if notice is None else f"{NOTICE} {notice} Patience -1."
    assert read_notice(page) == expected


def test_last_stamp_still_brings_its_notice_on_the_report(client, run_at_shift):
    *others, last = PAPER_IDS
    for student in others:
        stamp(client, student, "graded")

    response = stamp(client, last, "graded")

    page = client.get(response.headers["Location"], follow_redirects=True).text
    assert last == "Tom Reyes" and run_at_shift["stage"] == "shift"
    assert '<span class="title-text">Report</span>' in page
    assert f"{NOTICE} Tom Reyes should be REFERRED (Over limit)." in page


def test_asking_about_an_unstamped_paper_tells_nothing(client, run_at_shift):
    page = open_desk(client, stamped=PAPER_IDS["Dana Okafor"])

    assert run_at_shift["papers_today"][1]["your_stamp"] is None
    assert read_notice(page) is None


@pytest.mark.parametrize("kind", ["withdrawal", "appeal", "scholarship_loss"])
def test_form_is_stamped_approve_or_deny(app, client, run_at_shift, kind):
    change_run(app, {"papers_today.1.shown_to_player.kind": kind})

    page = print_paper(client, "Dana Okafor")

    assert run_at_shift["papers_today"][1]["id"] == PAPER_IDS["Dana Okafor"]
    assert 'name="decision" value="graded">APPROVE</button>' in page
    assert 'name="decision" value="referred">DENY</button>' in page
    assert "GRADED" not in page and "REFERRED" not in page
    assert f"<li>Kind: {kind.replace('_', ' ')}</li>" in page


def test_approved_form_scores_as_graded(app, client, run_at_shift):
    change_run(app, {"papers_today.1.shown_to_player.kind": "appeal"})

    response = stamp(client, "Dana Okafor", "graded")

    page = client.get(response.headers["Location"]).text
    stamp_every_paper(client)
    report = client.get("/run", follow_redirects=True).text
    assert find_run(app)["patience"] < run_at_shift["patience"]
    assert "should be DENY (Late)." in page
    assert 'data-decision="graded">APPROVE</strong>' in page
    assert 'data-decision="graded">APPROVE</strong>' in report
    assert 'data-decision="referred">DENY</strong>' in report


def test_essay_is_stamped_graded_or_referred(client, run_at_shift):
    page = print_paper(client, "Mei Chen")

    assert run_at_shift["papers_today"][2]["shown_to_player"]["kind"] == "essay"
    assert 'name="decision" value="graded">GRADED</button>' in page
    assert 'name="decision" value="referred">REFERRED</button>' in page


def test_rulebook_shows_the_rules_of_the_day(client, run_at_shift):
    panel = read_panel(open_desk(client), "Rulebook")

    assert run_at_shift["rulebook"] == RULES
    assert re.findall(r"<li>(.*?)</li>", panel) == RULES


def test_filing_cabinet_holds_todays_memo_and_stamped_papers(client, run_at_shift):
    stamp(client, "Mei Chen", "graded")

    cabinet = read_panel(open_desk(client), "Filing cabinet")

    assert "<h3>Day 1</h3>" in cabinet
    assert run_at_shift["memo"] in cabinet
    assert SHOWN[PAPER_IDS["Mei Chen"]]["excerpt"] in cabinet
    assert 'data-decision="graded">GRADED</strong>' in cabinet
    assert "Dana Okafor" not in cabinet


def test_filing_cabinet_keeps_earlier_days(
    app, client, run_at_shift, submission_service
):
    stamp_every_paper(client)
    change_run(app, {"stage": "report", "patience": 3})
    submission_service.post(BATCH_URL, json={**BATCH, "memo": "AI policy v1."})
    answer_with_rulebook(submission_service, 2)
    advance(client, 1, "report")
    advance(client, 2, "memo")

    cabinet = read_panel(open_desk(client), "Filing cabinet")

    day_1, day_2 = cabinet.split("<h3>Day 2</h3>")
    assert run_at_shift["memo"] in day_1 and "AI policy v1." in day_2
    assert day_1.count("<article") == len(PAPER_IDS)
    assert day_2.count("<article") == 0
    assert "answer_key" not in str(find_run(app)["filing_cabinet"])


def test_desk_says_nothing_about_the_answers(client, run_at_shift):
    stamp(client, "Dana Okafor", "referred")

    page = print_paper(client, "Priya Nandakumar")

    for paper in run_at_shift["papers_today"]:
        answer_key = paper["answer_key"]
        for secret in (*answer_key, answer_key["grievance"] or "grievance"):
            assert secret not in page
    for secret in (str(run_at_shift["seed"]), "truth", "Late", "Innocent", NOTICE):
        assert secret not in page


def test_desk_has_every_hook_the_script_needs(client, run_at_shift):
    page = print_paper(client, "Mei Chen")

    desk = page[page.index("data-desk") :]
    printout = read_printout(page)
    assert run_at_shift["stage"] == "shift"
    assert re.findall(r'data-view-button="(\w+)"', desk) == ["both", "monitor", "paper"]
    assert "data-stamp-mat" in desk and desk.count("data-stamp ") == 2
    for hook in ("data-print-animation", "data-skip-print", "data-move-to-mat"):
        assert hook in printout


def test_desk_swaps_in_place_and_keeps_the_open_panels(client, run_at_shift):
    page = print_paper(client, "Mei Chen")

    in_place = (
        'hx-boost="true" hx-push-url="false" '
        'hx-swap="innerHTML show:none" hx-sync="body:drop"'
    )
    assert page.count(in_place) == 2
    assert run_at_shift["day"] == 1
    assert 'id="rulebook-1" hx-preserve="true">' in page
    assert 'id="cabinet-1-0" hx-preserve="true">' in page


def test_keyboard_starts_at_the_printout_or_else_the_first_mail(client, run_at_shift):
    desk = open_desk(client)
    printing = print_paper(client, "Mei Chen")

    first = run_at_shift["papers_today"][0]
    focused = re.findall(r"<a [^>]*autofocus><img[^>]*>([^,]*)", desk)
    assert focused == [first["shown_to_player"]["student"]]
    assert desk.count("autofocus") == printing.count("autofocus") == 1
    assert "autofocus" in read_printout(printing)


def test_every_icon_on_the_monitor_is_one_of_our_files(client, run_at_shift):
    icons = set(re.findall(r'<img src="([^"]*)"', open_desk(client)))

    assert run_at_shift["stage"] == "shift"
    assert len(icons) == 3
    for icon in icons:
        assert client.get(icon).mimetype == "image/svg+xml"


def test_printer_display_says_whether_a_page_is_out(client, run_at_shift):
    waiting = open_desk(client)
    printed = print_paper(client, "Mei Chen")

    assert run_at_shift["day"] == 1
    assert "Pick a paper." in waiting
    assert "Printed." in printed
    assert "Pick a paper." not in printed


def test_the_shift_has_no_home_button_so_no_one_leaves_the_clock_by_accident(
    client, run_at_shift
):
    page = open_desk(client)

    assert run_at_shift["stage"] == "shift"
    assert 'class="button start-button"' not in page
