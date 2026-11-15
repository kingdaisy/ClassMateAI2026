"""Validated public contracts; production storage IDs are deliberately unconstrained."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator

Nonempty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Decision = Literal["sufficient", "insufficient", "conflicting"]
ErrorCategory = Literal[
    "input_validation",
    "retrieval_error",
    "configuration_error",
    "model_error",
    "assessment_validation",
    "citation_validation",
    "logging_error",
    "workflow_error",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, revalidate_instances="always")


class QuestionInput(StrictModel):
    question: Nonempty = Field(max_length=20000)
    corpus_id: Nonempty
    retrieval_limit: int = Field(default=8, ge=1, le=100, strict=True)


class Passage(StrictModel):
    passage_id: Nonempty
    text: Nonempty
    source_filename: Nonempty
    page_number: int | None = Field(default=None, ge=1, strict=True)
    source_locator: Nonempty | None = None
    metadata: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def require_locator(self):
        if self.page_number is None and self.source_locator is None:
            raise ValueError("A genuine page number or source locator is required")
        return self


class EvidenceAssessment(StrictModel):
    decision: Decision
    supporting_passage_ids: list[Nonempty]
    explanation: Nonempty = Field(max_length=1200)
    missing_information: list[Nonempty]


class GeneratedAnswer(StrictModel):
    answer_text: Nonempty
    cited_passage_ids: list[Nonempty] = Field(min_length=1)


class Citation(StrictModel):
    passage_id: str
    source_filename: str
    page_number: int | None
    source_locator: str | None
    metadata: dict[str, JsonValue]


class CourseResult(StrictModel):
    choice: Literal["A", "B", "C", "D"] | None = None
    path: str | None = None
    run_id: str
    question: str
    corpus_id: str
    status: Literal["answered", "abstained", "error"]
    answer_text: str
    citations: list[Citation] = Field(default_factory=list)
    abstention_reason: Literal["no_evidence", "insufficient", "conflicting"] | None = None
    error_category: ErrorCategory | None = None


class RunConfig(StrictModel):
    max_attempts: int = Field(default=2, ge=1, le=2)
    prompt_version: str = "course-only-v1"
