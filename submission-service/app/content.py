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
RULE_NAMES = (
    "staff_exempt",
    "my_courses",
    "on_time",
    "on_roster",
    "word_limit",
    "ai_phrase",
    "detector",
    "real_citations",
    "form_rule",
)
RuleName = Literal[*RULE_NAMES]
GENERATION_2_AI_SLOT = "generation_2_ai"
GENERATED_PAPER_SLOTS = ("policy_gets_right", "roster_typo", GENERATION_2_AI_SLOT)
GeneratedPaperSlot = Literal[*GENERATED_PAPER_SLOTS]


class ContentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Day(ContentModel):
    day: int = Field(ge=0, le=5)
    memo: str
    rules_in_force: list[RuleName]
    generated_papers: list[GeneratedPaperSlot]


class WeekContent(ContentModel):
    days: list[Day]


class Assignment(ContentModel):
    day: int = Field(ge=0, le=5)
    deadline: datetime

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

    @field_validator("deadline")
    @classmethod
    def require_naive_deadline(cls, value):
        if value.utcoffset() is not None:
            raise ValueError("deadline must not include a time zone")
        return value


class Course(ContentModel):
    code: str
    title: str
    assignments: list[Assignment] = Field(min_length=1)
    word_limit: int = Field(gt=0)
    library: list[str]

    @field_validator("assignments")
    @classmethod
    def require_unique_assignment_days(cls, value):
        days = [assignment.day for assignment in value]
        if len(days) != len(set(days)):
            raise ValueError("assignment days must be unique")
        return value


class CoursesContent(ContentModel):
    courses: list[Course]


class Student(ContentModel):
    name: str
    student_id: str


class RosterContent(ContentModel):
    roster: list[Student]

    @field_validator("roster")
    @classmethod
    def require_unique_students(cls, value):
        names = [student.name for student in value]
        if len(names) != len(set(names)):
            raise ValueError("roster names must be unique")

        student_ids = [student.student_id for student in value]
        if len(student_ids) != len(set(student_ids)):
            raise ValueError("roster student IDs must be unique")

        return value


class PhrasesContent(ContentModel):
    phrases: list[str]


class FragmentsContent(ContentModel):
    fragments: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)

    @field_validator("fragments")
    @classmethod
    def require_unique_fragments(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("fragments must be unique")
        return value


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

    @field_validator("submitted")
    @classmethod
    def require_naive_submission_time(cls, value):
        if value.utcoffset() is not None:
            raise ValueError("submitted must not include a time zone")
        return value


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
    "fragments.yaml": FragmentsContent,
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


def find_day(content, day):
    if "week" not in content:
        return None

    for week_day in content["week"].days:
        if week_day.day == day:
            return week_day

    return None
