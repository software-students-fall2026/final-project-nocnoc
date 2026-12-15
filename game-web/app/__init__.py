import os
from datetime import timedelta

from flask import Flask, current_app, render_template
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app import leaderboard, login, lounges, packs, players, shop, story_run

MONGO_TIMEOUT_MS = 2000
# Our forms are a few short fields. Anything bigger is refused before it is read.
MAX_FORM_BYTES = 16 * 1024
AREAS = (login, players, story_run, shop, leaderboard, lounges, packs)
COOKIE_SETTINGS = {
    "SESSION_COOKIE_SECURE": True,
    "SESSION_COOKIE_HTTPONLY": True,
    "SESSION_COOKIE_SAMESITE": "Lax",
    "PERMANENT_SESSION_LIFETIME": timedelta(days=7),
}
ERROR_MESSAGES = {
    403: "Whoa! We stopped that to keep you safe.",
    404: "This page is not here. Maybe it went home for the day.",
    405: "That button does not work like that.",
    413: "That is way too much to send at once.",
    502: "The mail room is not answering. Wait a moment and try again!",
}
OTHER_ERROR = "Oops, something went wrong. Try again!"


def create_app(config=None):
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.update(COOKIE_SETTINGS, MAX_CONTENT_LENGTH=MAX_FORM_BYTES)
    app.config.update(config or read_settings())
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

    app.add_url_rule("/health", view_func=check_health)
    app.register_error_handler(HTTPException, show_error)
    for area in AREAS:
        app.register_blueprint(area.blueprint)

    return app


def read_settings():
    return {
        "SECRET_KEY": os.environ["SECRET_KEY"],
        "SUBMISSION_URL": os.environ["SUBMISSION_URL"],
        "MONGO_CLIENT": MongoClient(
            os.environ["MONGO_URI"], serverSelectionTimeoutMS=MONGO_TIMEOUT_MS
        ),
    }


def check_health():
    try:
        current_app.config["MONGO_CLIENT"].admin.command("ping")
    except PyMongoError:
        return {"status": "database unreachable"}, 503

    return {"status": "ok"}


def show_error(error):
    message = ERROR_MESSAGES.get(error.code, OTHER_ERROR)
    return render_template("error.html", message=message), error.code
