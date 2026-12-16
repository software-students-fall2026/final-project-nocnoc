"""Player pages: home, profile, story reset, campus map and character."""

from flask import Blueprint, redirect, render_template, request, session, url_for

from app.endings import ENDINGS
from app.login import login_required, players_collection
from app.story_run import finish_run, find_run, is_page_current, match_stage

RESET_QUESTION = "Throw away your story? Your stats stay."
PICK_FROM_LIST = "Pick from the list."
# The character is cosmetic, so a player picks it from these lists only.
CHARACTER_CHOICES = {
    "name": (
        "Professor Alder",
        "Professor Brennan",
        "Professor Castillo",
        "Professor Duval",
        "Professor Iwata",
    ),
    "avatar": ("glasses", "bow_tie", "cardigan", "beard"),
    "title": ("Adjunct", "Lecturer", "Assistant Professor", "Associate Professor"),
}

blueprint = Blueprint("players", __name__)


@blueprint.get("/")
@login_required
def show_home():
    """Show the home page, which offers to continue a story if there is one."""
    has_run = find_run() is not None
    return render_template("home.html", has_run=has_run)


@blueprint.get("/profile")
@login_required
def show_profile():
    """Show the player's stats and character, with Reset if there is a story."""
    player = find_player({"stats": 1, "character": 1, "story_run": 1})
    return render_template(
        "profile.html",
        stats=describe_stats(player["stats"]),
        character=describe_character(player["character"]),
        has_run=player["story_run"] is not None,
    )


@blueprint.get("/profile/reset")
@login_required
def ask_to_reset():
    """Ask before throwing the story away; with no story, go to the profile."""
    run = find_run()
    if run is None:
        return redirect(url_for("players.show_profile"))

    return render_template("ask.html", **describe_reset_question(run))


@blueprint.post("/profile/reset")
@login_required
def reset_story():
    """A newer story at the same day and stage, or a run with no id, never matches."""
    run = find_run()
    run_id = None if run is None else run.get("run_id")
    if (
        run_id is not None
        and is_page_current(run)
        and request.form.get("run") == run_id
    ):
        clear_run(run)

    return redirect(url_for("players.show_profile"))


@blueprint.get("/map")
@login_required
def show_map():
    """Show the campus map, or send a player with no character to make one."""
    player = find_player({"character": 1})
    if player["character"] is None:
        return redirect(url_for("players.show_creator"))

    return render_template("map.html", places=list_places())


@blueprint.get("/character")
@login_required
def show_creator():
    """Show the character creator, or the map once the player has a character."""
    if find_player({"character": 1})["character"] is not None:
        return redirect(url_for("players.show_map"))

    return render_creator()


@blueprint.post("/character")
@login_required
def choose_character():
    """Save the picked character once; a pick not from the lists gets 400."""
    character = read_character()
    if character is None:
        return render_creator(PICK_FROM_LIST), 400

    set_once = {"username": session["username"], "character": None}
    players_collection().update_one(set_once, {"$set": {"character": character}})
    return redirect(url_for("players.show_map"))


def describe_reset_question(run):
    """The seed never reaches the browser, so the random run id names the run."""
    fields = {"day": run["day"], "stage": run["stage"], "run": run.get("run_id", "")}

    return {
        "title": "Reset story",
        "question": RESET_QUESTION,
        "place": "Library",
        "action": url_for("players.reset_story"),
        "fields": fields,
        "back": url_for("players.show_profile"),
    }


def clear_run(run):
    """Matches nothing once another tab has moved the run on or started a new one."""
    if run["stage"] == "ended":
        # An ending is counted, as New story counts it, so Reset never loses one.
        finish_run(run)
        return

    no_run = {"$set": {"story_run": None}}
    players_collection().update_one(match_stage(run, run["stage"]), no_run)


def list_places():
    """List the places on the map and the page each one opens."""
    run_page = url_for("story_run.show_run")

    return [
        {"name": "Dean's office", "icon": "dean.svg", "href": run_page},
        {"name": "Your office", "icon": "office.svg", "href": run_page},
        {"name": "Registrar", "icon": "registrar.svg", "href": run_page},
        {
            "name": "Faculty lounge",
            "icon": "lounge.svg",
            "href": url_for("lounges.show_lounges"),
        },
        {
            "name": "Library",
            "icon": "library.svg",
            "href": url_for("players.show_profile"),
        },
    ]


def render_creator(error=None):
    """Render the character creator with its choices and any error."""
    avatars = [describe_avatar(avatar) for avatar in CHARACTER_CHOICES["avatar"]]
    return render_template(
        "character.html", choices=CHARACTER_CHOICES, avatars=avatars, error=error
    )


def describe_character(character):
    """Add the avatar's label and image to the character, if there is one."""
    if character is None:
        return None

    return {**character, "avatar": describe_avatar(character["avatar"])}


def describe_avatar(avatar):
    """File names use hyphens, as the other icons do."""
    words = avatar.replace("_", " ")

    return {
        "value": avatar,
        "label": words.capitalize(),
        "image": f"icons/avatar-{words.replace(' ', '-')}.svg",
    }


def read_character():
    """Read the character from the form, or None if a pick is not listed."""
    character = {field: request.form.get(field) for field in CHARACTER_CHOICES}
    for field, choices in CHARACTER_CHOICES.items():
        if character[field] not in choices:
            return None

    return character


def find_player(fields):
    """Read these fields of the signed-in player."""
    return players_collection().find_one({"username": session["username"]}, fields)


def describe_stats(stats):
    """Turn the stored stats into the rows the profile shows."""
    guesses = stats["lounge_guesses"]

    return {
        "stories_finished": stats["stories_finished"],
        "best_score": stats["best_score"],
        "endings": count_endings(stats["endings_reached"]),
        "students_saved": stats["students_saved"],
        "students_wrongly_referred": stats["students_wrongly_referred"],
        "lounge_guesses": f"{guesses['correct']} of {guesses['total']}",
    }


def count_endings(endings_reached):
    """Every ending is listed, so one not reached yet shows 0."""
    counts = []
    for key, ending in ENDINGS.items():
        counts.append({"name": ending["name"], "count": endings_reached.get(key, 0)})

    return counts
