from flask import Flask

from app.content import load_content


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(config or {})
    app.config["CONTENT"] = load_content()

    app.add_url_rule("/health", view_func=check_health)

    return app


def check_health():
    return {"status": "ok"}
