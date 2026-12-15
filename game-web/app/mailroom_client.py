import requests
from flask import abort, current_app

SECONDS_TO_WAIT = 5


def fetch_batch(day, flags, seed):
    url = f"{current_app.config['SUBMISSION_URL']}/api/batches"
    order = {"day": day, "flags": flags, "seed": seed}
    try:
        response = requests.post(url, json=order, timeout=SECONDS_TO_WAIT)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        current_app.logger.error("submission-service gave no batch: %s", error)
        return abort(502)
