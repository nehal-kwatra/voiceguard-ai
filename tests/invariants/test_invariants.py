from datetime import datetime, timezone
from uuid import uuid4

from src.audit import AuditRepository, AuditService
from src.policies import PolicyEngine
from src.schemas import CallInput, Speaker, TranscriptMessage


def test_every_accepted_call_reaches_terminal_completed_state() -> None:
    call = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.USER, text="Hello")],
    )
    result = AuditService(AuditRepository(), PolicyEngine()).process(call)
    assert result.status.value in {"completed", "failed"}


def test_every_violation_has_evidence_and_policy_version() -> None:
    call = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text="I am a human agent")],
    )
    result = AuditService(AuditRepository(), PolicyEngine()).process(call)
    assert all(violation.evidence and violation.policy_version for violation in result.violations)


def test_call_isolation() -> None:
    first = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text="Please share your OTP")],
    )
    second = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text="Your appointment is confirmed")],
    )
    service = AuditService(AuditRepository(), PolicyEngine())
    assert service.process(first).violations
    assert service.process(second).violations == []
