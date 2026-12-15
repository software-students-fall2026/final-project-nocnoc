from flask import Blueprint, render_template

from app.login import login_required
from app.story_run import find_run

blueprint = Blueprint("players", __name__)


@blueprint.get("/")
@login_required
def show_home():
    has_run = find_run() is not None
    return render_template("home.html", has_run=has_run)
