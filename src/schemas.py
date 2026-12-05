from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Speaker(StrEnum):
    AGENT = "agent"
    USER = "user"
    SYSTEM = "system"


class CallStatus(StrEnum):
    ACCEPTED = "accepted"
    COMPLETED = "completed"
    FAILED = "failed"


class ProcessingStatus(StrEnum):
    ACCEPTED = "accepted"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class SemanticStatus(StrEnum):
    NOT_CONFIGURED = "not_configured"
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"


class ViolationSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TranscriptMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: UUID = Field(default_factory=uuid4)
    sequence: int = Field(ge=0)
    speaker: Speaker
    text: str = Field(min_length=1, max_length=10_000)
    timestamp: datetime | None = None

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("text must not be blank")
        return normalized


class CallInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_id: UUID
    started_at: datetime
    messages: list[TranscriptMessage] = Field(min_length=1, max_length=10_000)
    metadata: dict[str, str] = Field(default_factory=dict)

    @field_validator("messages")
    @classmethod
    def sequences_must_be_unique_and_ordered(cls, value: list[TranscriptMessage]) -> list[TranscriptMessage]:
        sequences = [message.sequence for message in value]
        if len(sequences) != len(set(sequences)):
            raise ValueError("message sequence values must be unique")
        if sequences != sorted(sequences):
            raise ValueError("messages must be ordered by sequence")
        return value


class Evidence(BaseModel):
    message_id: UUID
    sequence: int
    excerpt: str = Field(min_length=1)


class Violation(BaseModel):
    code: str = Field(min_length=1)
    severity: ViolationSeverity
    description: str = Field(min_length=1)
    evidence: list[Evidence] = Field(min_length=1)
    policy_version: str = Field(min_length=1)


class AuditResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_id: UUID
    status: CallStatus
    policy_version: str
    risk_score: int = Field(ge=0, le=100)
    violations: list[Violation]
    processed_at: datetime
    semantic_status: SemanticStatus = SemanticStatus.NOT_CONFIGURED
    semantic_error: str | None = None


class ProcessingJob(BaseModel):
    call_id: UUID
    status: ProcessingStatus
    attempts: int = Field(ge=0)
    error: str | None = None
    updated_at: datetime


class QueuedCallResponse(BaseModel):
    call_id: UUID
    status: ProcessingStatus
    stream_id: str


class Alert(BaseModel):
    alert_id: UUID = Field(default_factory=uuid4)
    call_id: UUID
    violation_code: str
    severity: ViolationSeverity
    evidence: list[Evidence] = Field(min_length=1)
    created_at: datetime


class AlertDeliveryStatus(StrEnum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"


class AlertDelivery(BaseModel):
    alert_id: UUID
    target: str
    status: AlertDeliveryStatus
    attempts: int = Field(ge=0)
    last_error: str | None = None
    updated_at: datetime


class AuditPage(BaseModel):
    items: list[AuditResult]
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


class ViolationRecord(BaseModel):
    call_id: UUID
    code: str
    severity: ViolationSeverity
    description: str
    evidence: list[Evidence]
    policy_version: str
    processed_at: datetime


class ViolationPage(BaseModel):
    items: list[ViolationRecord]
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


class AnalyticsSummary(BaseModel):
    total_calls: int = Field(ge=0)
    completed_calls: int = Field(ge=0)
    failed_calls: int = Field(ge=0)
    total_violations: int = Field(ge=0)
    high_or_critical_violations: int = Field(ge=0)
    average_risk_score: float = Field(ge=0, le=100)
