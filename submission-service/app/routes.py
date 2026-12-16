"""The JSON endpoints game-web calls for a day's papers and rulebook."""

from http import HTTPStatus

from flask import Blueprint, current_app, request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .generator import generate_batch
from .rules import build_rulebook

FIRST_DAY = 0
LAST_DAY = 5
INVALID_REQUEST = {"error": "invalid request"}
NOT_FOUND = {"error": "not found"}

api = Blueprint("api", __name__)


class BatchRequest(BaseModel):
    """The body game-web sends to ask for a day's papers."""

    # strict, so a day of true or "1" is an invalid request, not day 1
    model_config = ConfigDict(extra="forbid", strict=True)

    day: int = Field(ge=FIRST_DAY, le=LAST_DAY)
    flags: list[str]
    seed: int


@api.post("/api/batches")
def create_batch():
    """Return the day's memo and papers, or an error for a bad body or unknown day."""
    try:
        body = BatchRequest.model_validate(request.get_json(silent=True))
    except ValidationError:
        return INVALID_REQUEST, HTTPStatus.BAD_REQUEST

    content = current_app.config["CONTENT"]
    batch = generate_batch(body.day, body.seed, body.flags, content)
    if batch is None:
        return NOT_FOUND, HTTPStatus.NOT_FOUND

    return batch


@api.get("/api/rulebook/<int:day>")
def show_rulebook(day):
    """Return the rules the player reads on the day, or 404 for an unknown day."""
    rulebook = build_rulebook(day, current_app.config["CONTENT"])
    if rulebook is None:
        return NOT_FOUND, HTTPStatus.NOT_FOUND

    return rulebook
