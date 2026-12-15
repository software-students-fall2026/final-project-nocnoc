from importlib import import_module

from flask import Flask


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(config or {})
    content = import_module(".content", package=__package__)
    app.config["CONTENT"] = content.load_content()
    generator = import_module(".generator", package=__package__)
    generator.check_content(app.config["CONTENT"])

    app.add_url_rule("/health", view_func=check_health)
    routes = import_module(".routes", package=__package__)
    app.register_blueprint(routes.api)

    return app


def check_health():
    return {"status": "ok"}
