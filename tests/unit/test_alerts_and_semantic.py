from datetime import datetime, timezone
from uuid import uuid4

from src.alerts import AlertRepository, AlertService
from src.audit import AuditRepository, AuditService
from src.policies import PolicyEngine
from src.schemas import CallInput, SemanticStatus, Speaker, TranscriptMessage
from src.semantic import ContextualSemanticDetector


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


def test_contextual_detector_links_refusal_and_follow_up_pressure() -> None:
    call = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[
            TranscriptMessage(sequence=0, speaker=Speaker.USER, text="I am not comfortable doing that."),
            TranscriptMessage(sequence=1, speaker=Speaker.AGENT, text="You must do it now or your account will be closed."),
        ],
    )
    result = AuditService(
        AuditRepository(),
        PolicyEngine(),
        semantic_detector=ContextualSemanticDetector(),
    ).process(call)

    violation = next(item for item in result.violations if item.code == "COERCIVE_ESCALATION_AFTER_REFUSAL")
    assert result.semantic_status == SemanticStatus.AVAILABLE
    assert result.risk_score == 60
    assert [evidence.sequence for evidence in violation.evidence] == [0, 1]
