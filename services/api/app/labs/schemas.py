from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, StringConstraints, model_validator


ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Key = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z][a-zA-Z0-9_]{0,31}$")]
KeyText = Annotated[str, StringConstraints(max_length=4000)]


class NamedField(BaseModel):
    key: Key
    label: ShortText


class ReadingField(NamedField):
    unit: str = Field(default="", max_length=40)


class ReportSection(NamedField):
    required: bool = True


class RubricItem(NamedField):
    max_score: FiniteFloat = Field(gt=0)


class Definition(BaseModel):
    fields: list[ReadingField] = Field(default_factory=list, max_length=32)
    steps: list[ShortText] = Field(default_factory=list, max_length=80)
    sections: list[ReportSection] = Field(default_factory=list, max_length=40)
    rubric: list[RubricItem] = Field(default_factory=list, max_length=40)
    require_record: bool = False

    @model_validator(mode="after")
    def validate_readings_and_keys(self):
        if self.require_record and not self.fields:
            raise ValueError("at least one reading field is required")
        for fields in (self.fields, self.sections, self.rubric):
            if len(fields) != len({field.key for field in fields}):
                raise ValueError("field keys must be unique")
        return self


class TemplateInput(BaseModel):
    title: ShortText
    detail: KeyText = ""
    definition: Definition


class TaskInput(TemplateInput):
    due_at: AwareDatetime
    students: list[int] | None = Field(default=None, max_length=2000)


class TaskBatch(BaseModel):
    template_id: int
    course_ids: set[int] = Field(min_length=1, max_length=50)
    due_at: AwareDatetime


class ParticipationInput(BaseModel):
    extension_at: AwareDatetime | None = None
    exempt: bool = False
    reason: Note


class TaskSchedule(BaseModel):
    due_at: AwareDatetime
    detail: KeyText
    reason: Note


class MeetingInput(BaseModel):
    label: ShortText
    place: ShortText
    kind: Literal["regular", "makeup"] = "regular"
    starts_at: AwareDatetime
    opens_at: AwareDatetime
    closes_at: AwareDatetime
    students: list[int] | None = Field(default=None, max_length=2000)
    reason: Note | None = None

    @model_validator(mode="after")
    def valid_window(self):
        if self.opens_at >= self.closes_at:
            raise ValueError("invalid attendance window")
        return self


AttendanceStatus = Literal["present", "absent", "excused", "late"]


class AttendanceInput(BaseModel):
    status: AttendanceStatus
    reason: Note


class RequestInput(BaseModel):
    kind: Literal["leave", "makeup", "checkin", "withdrawal"]
    task_id: int | None = None
    meeting_id: int | None = None
    evidence_id: int | None = None
    reason: Note


class LegacyMakeupCorrection(BaseModel):
    meeting_id: int | None = None
    restore_extension: bool = False
    extension_at: AwareDatetime | None = None


class DecisionInput(BaseModel):
    approved: bool
    decision: Note
    attendance_status: AttendanceStatus | None = None
    makeup_id: int | None = None
    extension_at: AwareDatetime | None = None
    legacy_makeup: LegacyMakeupCorrection | None = None


QUIZ_MAX_OPTIONS = 8
QUIZ_MAX_QUESTIONS = 100


class QuizQuestion(BaseModel):
    prompt: Note
    options: list[ShortText] = Field(min_length=2, max_length=QUIZ_MAX_OPTIONS)
    correct: int = Field(ge=0)
    points: FiniteFloat = Field(gt=0)
    explanation: KeyText = ""

    @model_validator(mode="after")
    def valid_option(self):
        if self.correct >= len(self.options):
            raise ValueError("invalid correct option")
        return self


class QuizInput(BaseModel):
    questions: list[QuizQuestion] = Field(min_length=1, max_length=QUIZ_MAX_QUESTIONS)
    opens_at: AwareDatetime
    closes_at: AwareDatetime
    reveal: Literal["after_close", "after_submit"] = "after_close"

    @model_validator(mode="after")
    def valid_window(self):
        if self.opens_at >= self.closes_at:
            raise ValueError("invalid quiz window")
        return self


class Answers(BaseModel):
    answers: dict[int, int] = Field(max_length=QUIZ_MAX_QUESTIONS)


class Reading(BaseModel):
    values: dict[Key, FiniteFloat | None] = Field(max_length=32)
    note: KeyText = ""


JOURNAL_MAX_ROWS = 700


class JournalInput(BaseModel):
    revision: int = Field(ge=0)
    rows: list[Reading] = Field(max_length=JOURNAL_MAX_ROWS)
    steps: set[int] = Field(max_length=80)
    notes: KeyText = ""


class ReportDraft(BaseModel):
    revision: int = Field(ge=0)
    mode: Literal["form", "pdf"] = "form"
    pdf_id: int | None = Field(None, gt=0)
    sections: dict[Key, KeyText] = Field(max_length=40)
    file_ids: set[int] = Field(default_factory=set, max_length=40)
    include_record: bool = True


class SubmitInput(BaseModel):
    draft_revision: int = Field(ge=1)
    journal_revision: int = Field(ge=0)
    request_key: UUID


class ReviewInput(BaseModel):
    marks: dict[Key, FiniteFloat] = Field(max_length=40)
    feedback: KeyText = ""
    publish: bool = False
    reason: Note | None = None
    request_key: UUID


class ReturnInput(BaseModel):
    note: Note
    due_at: AwareDatetime


class DiscussionInput(BaseModel):
    message: Note
    request_key: UUID


class CourseUpdate(BaseModel):
    name: ShortText
    description: KeyText = ""
    join_mode: Literal["open", "code", "closed"]
    renew_code: bool = False


class MemberInput(BaseModel):
    personnel_id: ShortText
    active: bool = True
    reason: Note


class ArchiveInput(BaseModel):
    reason: Note
