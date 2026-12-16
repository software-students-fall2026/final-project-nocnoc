"""The app factory, with the health check, error pages and security headers."""

import os
from datetime import timedelta

from flask import Flask, current_app, render_template, send_from_directory
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from app import leaderboard, login, lounges, packs, players, story_run

MONGO_TIMEOUT_MS = 2000
# Our forms are a few short fields. Anything bigger is refused before it is read.
MAX_FORM_BYTES = 16 * 1024
AREAS = (login, players, story_run, leaderboard, lounges, packs)
COOKIE_SETTINGS = {
    # The __Host- prefix makes browsers refuse a cookie set by any other address.
    "SESSION_COOKIE_NAME": "__Host-session",
    "SESSION_COOKIE_SECURE": True,
    "SESSION_COOKIE_HTTPONLY": True,
    "SESSION_COOKIE_SAMESITE": "Lax",
    "PERMANENT_SESSION_LIFETIME": timedelta(days=7),
}
ERROR_MESSAGES = {
    403: "Request blocked.",
    404: "Page not found.",
    405: "Not allowed.",
    413: "Too much to send.",
    502: "Mail room unavailable.",
}
OTHER_ERROR = "Something went wrong."
# The load balancer adds no headers, so every response gets these here.
SECURITY_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; form-action 'self'; base-uri 'self'; "
        "frame-ancestors 'none'"
    ),
}
# Express Mode rolls back a deploy on too many 4xx, so browsers must not get a 404.
FAVICON = "icons/rulebook.svg"


def create_app(config=None):
    """Build the app from a test config, or from the environment if none."""
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.update(COOKIE_SETTINGS, MAX_CONTENT_LENGTH=MAX_FORM_BYTES)
    app.config.update(config or read_settings())
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)

    app.add_url_rule("/health", view_func=check_health)
    app.add_url_rule("/favicon.ico", view_func=send_favicon)
    app.after_request(add_security_headers)
    app.register_error_handler(HTTPException, show_error)
    for area in AREAS:
        app.register_blueprint(area.blueprint)

    return app


def read_settings():
    """Read the secrets and addresses the app needs from the environment."""
    return {
        "SECRET_KEY": os.environ["SECRET_KEY"],
        "SUBMISSION_URL": os.environ["SUBMISSION_URL"],
        "MONGO_CLIENT": MongoClient(
            os.environ["MONGO_URI"], serverSelectionTimeoutMS=MONGO_TIMEOUT_MS
        ),
    }


def check_health():
    """Report whether the database answers a ping, with 503 if not."""
    try:
        current_app.config["MONGO_CLIENT"].admin.command("ping")
    except PyMongoError:
        return {"status": "database unreachable"}, 503

    return {"status": "ok"}


def show_error(error):
    """Render the error page with a short message and the error's code."""
    message = ERROR_MESSAGES.get(error.code, OTHER_ERROR)
    return render_template("error.html", message=message), error.code


def send_favicon():
    """Serve the rulebook icon to browsers that ask for /favicon.ico."""
    return send_from_directory(current_app.static_folder, FAVICON)


def add_security_headers(response):
    """Add the security headers to every response."""
    response.headers.update(SECURITY_HEADERS)

    return response
