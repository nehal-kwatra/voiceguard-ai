from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from src.audit import AuditRepository, AuditService
from src.policies import PolicyEngine
from src.schemas import CallInput, Speaker, TranscriptMessage


def test_processing_same_call_is_idempotent_and_retry_safe() -> None:
    call = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text="Please share your OTP.")],
    )
    service = AuditService(AuditRepository(), PolicyEngine())
    first = service.process(call)
    retry = service.process(call)
    assert first == retry
    assert first.status.value == "completed"
    assert len(first.violations) == 1


def test_concurrent_retries_produce_one_audit_record() -> None:
    call = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text="Please share your OTP.")],
    )
    repository = AuditRepository()
    service = AuditService(repository, PolicyEngine())

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(lambda _: service.process(call), range(32)))

    assert repository.count() == 1
    assert all(result == results[0] for result in results)


def test_safe_call_completes_with_zero_risk() -> None:
    call = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text="Your appointment is confirmed.")],
    )
    result = AuditService(AuditRepository(), PolicyEngine()).process(call)
    assert result.status.value == "completed"
    assert result.risk_score == 0
    assert result.violations == []
