"""Data models shared by every stage of PRGuard."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BugType(StrEnum):
    OFF_BY_ONE = "off_by_one"
    WRONG_COMPARISON = "wrong_comparison"
    WRONG_BOOLEAN_OPERATOR = "wrong_boolean_operator"
    MISSING_NONE_CHECK = "missing_none_check"
    SWAPPED_ARGUMENTS = "swapped_arguments"
    WRONG_VARIABLE = "wrong_variable"
    REMOVED_EXCEPTION_HANDLING = "removed_exception_handling"
    MUTABLE_DEFAULT_ARGUMENT = "mutable_default_argument"
    WRONG_RETURN_VALUE = "wrong_return_value"
    OTHER = "other"
    NONE = "none"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class VerificationStatus(StrEnum):
    VERIFIED = "verified"
    TESTS_PASS = "tests_pass"
    FAILED = "failed"
    UNTESTED = "untested"


class FunctionSample(Model):
    """One training or evaluation example."""

    id: str
    repo_group: str
    source: Literal["mined", "synthetic", "bugsinpy", "clean"]
    file_path: str
    function_name: str
    code: str
    label: Literal[0, 1]
    pair_id: str | None = None
    bug_type: BugType | None = None
    bug_lines: list[int] = Field(default_factory=list)
    fixed_code: str | None = None
    message: str = ""
    licence: str


class Finding(Model):
    """What the LLM returns. `line` is 1-based within the function, not the file."""

    has_bug: bool
    bug_type: BugType
    line: int | None
    severity: Severity
    explanation: str
    fixed_function: str | None

    @model_validator(mode="after")
    def _clean_findings_carry_no_fix(self) -> "Finding":
        if not self.has_bug:
            self.bug_type, self.line, self.fixed_function = BugType.NONE, None, None
        elif self.bug_type is BugType.NONE:  # the model can contradict itself
            self.bug_type = BugType.OTHER
        return self


class ReviewedFinding(Model):
    """A Finding tied to the function it is about."""

    file_path: str
    function_name: str
    start_line: int
    end_line: int
    detector_score: float
    finding: Finding
    verification_status: VerificationStatus = VerificationStatus.UNTESTED
    verification_reason: str = ""
    original_function: str = ""  # to show the fix as a diff
    repaired: bool = False  # the fix is the model's second attempt


class DetectorScore(Model):
    file_path: str
    function_name: str
    score: float
    selected: bool


class RunMetrics(Model):
    peak_memory_mb: float = 0.0
    model_load_seconds: float = 0.0
    llm_seconds: float = 0.0
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


class ReviewResult(Model):
    pr_number: int | None
    head_sha: str
    findings: list[ReviewedFinding]
    detector_scores: list[DetectorScore]
    verification_status: VerificationStatus
    runtime_seconds: float
    model_versions: dict[str, str]
    truncated: bool
    errors: list[str] = Field(default_factory=list)
    metrics: RunMetrics = Field(default_factory=RunMetrics)
