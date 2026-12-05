from datetime import datetime, timezone
from uuid import uuid4

from src.analytics import AnalyticsService
from src.audit import AuditRepository, AuditService
from src.policies import PolicyEngine
from src.schemas import CallInput, Speaker, TranscriptMessage


def make_call(text: str) -> CallInput:
    return CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text=text)],
    )


def test_analytics_summary_aggregates_audit_results() -> None:
    repository = AuditRepository()
    service = AuditService(repository, PolicyEngine())
    service.process(make_call("Your appointment is confirmed."))
    service.process(make_call("Please share your OTP."))

    summary = AnalyticsService(repository).summarize()

    assert summary.total_calls == 2
    assert summary.completed_calls == 2
    assert summary.failed_calls == 0
    assert summary.total_violations == 1
    assert summary.high_or_critical_violations == 1
    assert summary.average_risk_score == 30
