import requests
from flask import abort, current_app

SECONDS_TO_WAIT = 5


def fetch_batch(day, flags, seed):
    order = {"day": day, "flags": flags, "seed": seed}
    return ask_mail_room("POST", "/api/batches", order)


def fetch_rulebook(day):
    return ask_mail_room("GET", f"/api/rulebook/{day}")


def ask_mail_room(method, path, order=None):
    url = f"{current_app.config['SUBMISSION_URL']}{path}"
    try:
        response = requests.request(method, url, json=order, timeout=SECONDS_TO_WAIT)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        current_app.logger.error("submission-service gave no answer: %s", error)
        return abort(502)
