from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from src.alerts import AlertService
from src.delivery import AlertDeliveryService, InMemoryAlertDeliveryRepository
from src.main import app
from src.schemas import Alert, AlertDeliveryStatus, Evidence, ViolationSeverity


class CountingNotifier:
    target = "test-notifier"

    def __init__(self, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail

    def send(self, alert: Alert) -> None:
        self.calls += 1
        if self.fail:
            raise RuntimeError("temporary failure")


def make_alert() -> Alert:
    return Alert(
        call_id=uuid4(),
        violation_code="TEST",
        severity=ViolationSeverity.HIGH,
        evidence=[Evidence(message_id=uuid4(), sequence=0, excerpt="evidence")],
        created_at=datetime.now(timezone.utc),
    )


def test_delivery_is_idempotent_after_success() -> None:
    alert = make_alert()
    notifier = CountingNotifier()
    service = AlertDeliveryService(InMemoryAlertDeliveryRepository(), [notifier])

    first = service.deliver(alert)
    second = service.deliver(alert)

    assert first[0].status == AlertDeliveryStatus.DELIVERED
    assert second[0].status == AlertDeliveryStatus.DELIVERED
    assert second[0].attempts == 1
    assert notifier.calls == 1


def test_delivery_failure_is_recorded_without_raising() -> None:
    notifier = CountingNotifier(fail=True)
    service = AlertDeliveryService(InMemoryAlertDeliveryRepository(), [notifier])

    result = service.deliver(make_alert())[0]

    assert result.status == AlertDeliveryStatus.FAILED
    assert result.attempts == 1
    assert result.last_error == "temporary failure"


def test_dashboard_audit_and_violation_pages_are_queryable() -> None:
    client = TestClient(app)
    audit_page = client.get("/v1/audits?offset=0&limit=10")
    violation_page = client.get("/v1/violations?offset=0&limit=10")

    assert audit_page.status_code == 200
    assert violation_page.status_code == 200
    assert audit_page.json()["total"] >= 1
    assert violation_page.json()["total"] >= 1
