"""Models for the YAML content files, and the loader that checks them at startup."""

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
    """Base for every content model: unknown keys are errors, and content is frozen."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Day(ContentModel):
    """One day of the week: its memo, the rules in force and the papers to generate."""

    day: int = Field(ge=0, le=5)
    memo: str
    rules_in_force: list[RuleName]
    generated_papers: list[GeneratedPaperSlot]


class WeekContent(ContentModel):
    """The days in week.yaml."""

    days: list[Day]


class Assignment(ContentModel):
    """A course's assignment for one day, due at a time with no time zone."""

    day: int = Field(ge=0, le=5)
    deadline: datetime

    @field_validator("deadline", mode="before")
    @classmethod
    def require_deadline_time(cls, value):
        """Reject a deadline given as a date alone, with no time."""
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
        """Reject a deadline with a time zone, since in-game times have none."""
        if value.utcoffset() is not None:
            raise ValueError("deadline must not include a time zone")
        return value


class Course(ContentModel):
    """One course: its assignments, word limit and library of real books."""

    code: str
    title: str
    assignments: list[Assignment] = Field(min_length=1)
    word_limit: int = Field(gt=0)
    library: list[str]

    @field_validator("assignments")
    @classmethod
    def require_unique_assignment_days(cls, value):
        """Reject two assignments on one day, so each day has one deadline."""
        days = [assignment.day for assignment in value]
        if len(days) != len(set(days)):
            raise ValueError("assignment days must be unique")
        return value


class CoursesContent(ContentModel):
    """The courses in courses.yaml."""

    courses: list[Course]


class Student(ContentModel):
    """One student on the roster."""

    name: str
    student_id: str


class RosterContent(ContentModel):
    """The roster in roster.yaml."""

    roster: list[Student]

    @field_validator("roster")
    @classmethod
    def require_unique_students(cls, value):
        """Reject a repeated name or ID, since the rules look students up by name."""
        names = [student.name for student in value]
        if len(names) != len(set(names)):
            raise ValueError("roster names must be unique")

        student_ids = [student.student_id for student in value]
        if len(student_ids) != len(set(student_ids)):
            raise ValueError("roster student IDs must be unique")

        return value


class PhrasesContent(ContentModel):
    """The listed AI phrases in phrases.yaml."""

    phrases: list[str]


class FragmentsContent(ContentModel):
    """The sentences in fragments.yaml that generated papers are built from."""

    fragments: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)

    @field_validator("fragments")
    @classmethod
    def require_unique_fragments(cls, value):
        """Reject a repeated sentence, so no two papers in a run share one."""
        if len(value) != len(set(value)):
            raise ValueError("fragments must be unique")
        return value


class Paper(ContentModel):
    """What the player sees on a paper."""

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
        """Reject a submission time with a time zone, since in-game times have none."""
        if value.utcoffset() is not None:
            raise ValueError("submitted must not include a time zone")
        return value


class GradedPolicySays(ContentModel):
    """The policy's answer for a paper it grades, which has no reason."""

    decision: Literal["graded"]
    reason: None


class ReferredPolicySays(ContentModel):
    """The policy's answer for a paper it refers, with the reason."""

    decision: Literal["referred"]
    reason: ReferralReason


PolicySays = Annotated[
    GradedPolicySays | ReferredPolicySays,
    Field(discriminator="decision"),
]


class AnswerKey(ContentModel):
    """The truth about a paper and the flags each stamp sets, kept from the player."""

    really_ai_written: bool
    deserves_referral: bool
    policy_says: PolicySays
    grievance: str | None
    if_graded_set_flags: list[str]
    if_referred_set_flags: list[str]


class StoryPaper(ContentModel):
    """One paper in a story, with the flags it waits for and its answer key."""

    id: str
    day: int = Field(ge=0, le=5)
    role: Literal["meet", "pressure", "collision", "consequence", "epilogue"]
    appears_only_if_flags: list[str]
    clue: str | None = None
    paper: Paper
    answer_key: AnswerKey


class StoryContent(ContentModel):
    """One story file and the papers it adds to the week."""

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
    """Read one YAML file and check it against its model."""
    content = yaml.safe_load(path.read_text(encoding="utf-8"))

    return model.model_validate(content)


def load_content(content_directory=None):
    """Read and check every YAML file in the folder; a missing folder gives none."""
    if content_directory is None:
        content_directory = CONTENT_DIRECTORY

    if not content_directory.exists():
        return {}

    content = {}
    for path in sorted(content_directory.rglob("*.yaml")):
        content = add_content_file(content, content_directory, path)

    return content


def add_content_file(content, content_directory, path):
    """Add a top-level file or a story, and refuse a file in any other folder."""
    relative_path = path.relative_to(content_directory)
    if len(relative_path.parts) == 1:
        return add_root_content_file(content, path)

    if len(relative_path.parts) == 2 and relative_path.parts[0] == "stories":
        stories = content.setdefault("stories", {})
        stories[path.stem] = read_content_file(path, StoryContent)
        return content

    raise ValueError(f"No content schema for {relative_path.as_posix()}")


def add_root_content_file(content, path):
    """Check the file against the model for its name, and refuse an unknown name."""
    model = CONTENT_MODELS.get(path.name)
    if model is None:
        raise ValueError(f"No content schema for {path.name}")

    content[path.stem] = read_content_file(path, model)

    return content


def find_day(content, day):
    """Return the week.yaml entry for a day, or None if the week has no such day."""
    if "week" not in content:
        return None

    for week_day in content["week"].days:
        if week_day.day == day:
            return week_day

    return None
