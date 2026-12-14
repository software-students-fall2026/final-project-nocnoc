from flask import Blueprint, render_template, session

from app.login import login_required

blueprint = Blueprint("players", __name__)


@blueprint.get("/")
@login_required
def show_home():
    return render_template("home.html", username=session["username"])
