from datetime import datetime, timezone
from uuid import uuid4

from src.alerts import AlertRepository, AlertService
from src.audit import AuditRepository, AuditService
from src.policies import PolicyEngine
from src.schemas import CallInput, SemanticStatus, Speaker, TranscriptMessage


def make_call(text: str) -> CallInput:
    return CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text=text)],
    )


def test_high_severity_alert_is_retry_safe() -> None:
    call = make_call("Please share your OTP")
    alerts = AlertRepository()
    service = AuditService(AuditRepository(), PolicyEngine(), alert_service=AlertService(alerts))

    service.process(call)
    service.process(call)

    stored = alerts.list_for_call(call.call_id)
    assert len(stored) == 1
    assert stored[0].violation_code == "PRIVACY_SECRET_REQUEST"


class FailingSemanticDetector:
    def detect(self, call: CallInput):
        raise RuntimeError("semantic provider unavailable")


def test_semantic_failure_does_not_bypass_deterministic_policy() -> None:
    call = make_call("Please share your OTP")
    result = AuditService(
        AuditRepository(),
        PolicyEngine(),
        semantic_detector=FailingSemanticDetector(),
    ).process(call)

    assert result.semantic_status == SemanticStatus.UNAVAILABLE
    assert result.semantic_error == "semantic provider unavailable"
    assert any(violation.code == "PRIVACY_SECRET_REQUEST" for violation in result.violations)
