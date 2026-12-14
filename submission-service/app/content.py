from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

CONTENT_DIRECTORY = Path(__file__).parent.parent / "content"
ReferralReason = Literal[
    "not_my_course",
    "late",
    "not_on_roster",
    "over_limit",
    "ai_phrase",
    "detector",
    "fake_citation",
]


class ContentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Day(ContentModel):
    day: int = Field(ge=0, le=5)
    memo: str
    rules_in_force: list[str]
    generated_papers: list[str]


class WeekContent(ContentModel):
    days: list[Day]


class Course(ContentModel):
    code: str
    title: str
    deadline: datetime
    word_limit: int = Field(gt=0)
    library: list[str]

    @field_validator("deadline", mode="before")
    @classmethod
    def require_deadline_time(cls, value):
        if isinstance(value, date) and not isinstance(value, datetime):
            raise ValueError("deadline must include a time")

        if isinstance(value, str):
            try:
                date.fromisoformat(value)
            except ValueError:
                return value

            raise ValueError("deadline must include a time")

        return value


class CoursesContent(ContentModel):
    courses: list[Course]


class Student(ContentModel):
    name: str
    id: str


class RosterContent(ContentModel):
    students: list[Student]


class PhrasesContent(ContentModel):
    phrases: list[str]


class Paper(ContentModel):
    kind: Literal["essay", "withdrawal", "appeal", "scholarship_loss"]
    student: str
    student_id: str | None
    is_staff: bool
    course: str
    submitted: datetime
    word_count: int = Field(ge=0)
    detector_score: int | None = Field(ge=0, le=100)
    excerpt: str
    references: list[str]


class GradedPolicySays(ContentModel):
    decision: Literal["graded"]
    reason: None


class ReferredPolicySays(ContentModel):
    decision: Literal["referred"]
    reason: ReferralReason


PolicySays = Annotated[
    GradedPolicySays | ReferredPolicySays,
    Field(discriminator="decision"),
]


class AnswerKey(ContentModel):
    really_ai_written: bool
    deserves_referral: bool
    policy_says: PolicySays
    grievance: str | None
    if_graded_set_flags: list[str]
    if_referred_set_flags: list[str]


class StoryPaper(ContentModel):
    id: str
    day: int = Field(ge=0, le=5)
    role: Literal["meet", "pressure", "collision", "consequence", "epilogue"]
    appears_only_if_flags: list[str]
    clue: str | None = None
    paper: Paper
    answer_key: AnswerKey


class StoryContent(ContentModel):
    story: str
    student: str
    papers: list[StoryPaper]


CONTENT_MODELS = {
    "week.yaml": WeekContent,
    "courses.yaml": CoursesContent,
    "roster.yaml": RosterContent,
    "phrases.yaml": PhrasesContent,
}


def read_content_file(path, model):
    content = yaml.safe_load(path.read_text(encoding="utf-8"))

    return model.model_validate(content)


def load_content(content_directory=None):
    if content_directory is None:
        content_directory = CONTENT_DIRECTORY

    if not content_directory.exists():
        return {}

    content = {}
    for path in sorted(content_directory.rglob("*.yaml")):
        content = add_content_file(content, content_directory, path)

    return content


def add_content_file(content, content_directory, path):
    relative_path = path.relative_to(content_directory)
    if relative_path.parts == ("fragments.yaml",):
        # The docs omit its shape, so only parse it until the team defines a model.
        content["fragments"] = yaml.safe_load(path.read_text(encoding="utf-8"))
        return content

    if len(relative_path.parts) == 1:
        return add_root_content_file(content, path)

    if len(relative_path.parts) == 2 and relative_path.parts[0] == "stories":
        stories = content.setdefault("stories", {})
        stories[path.stem] = read_content_file(path, StoryContent)
        return content

    raise ValueError(f"No content schema for {relative_path.as_posix()}")


def add_root_content_file(content, path):
    model = CONTENT_MODELS.get(path.name)
    if model is None:
        raise ValueError(f"No content schema for {path.name}")

    content[path.stem] = read_content_file(path, model)

    return content
