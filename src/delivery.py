import json
import os
from datetime import datetime, timezone
from threading import Lock
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import UUID

import psycopg

from src.schemas import Alert, AlertDelivery, AlertDeliveryStatus


class AlertDeliveryRepositoryProtocol(Protocol):
    def get(self, alert_id: UUID, target: str) -> AlertDelivery | None: ...

    def save(self, delivery: AlertDelivery) -> AlertDelivery: ...


class AlertNotifier(Protocol):
    target: str

    def send(self, alert: Alert) -> None: ...


class InMemoryAlertDeliveryRepository:
    def __init__(self) -> None:
        self._items: dict[tuple[UUID, str], AlertDelivery] = {}
        self._lock = Lock()

    def get(self, alert_id: UUID, target: str) -> AlertDelivery | None:
        with self._lock:
            return self._items.get((alert_id, target))

    def save(self, delivery: AlertDelivery) -> AlertDelivery:
        with self._lock:
            self._items[(delivery.alert_id, delivery.target)] = delivery
            return delivery


class PostgresAlertDeliveryRepository:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def get(self, alert_id: UUID, target: str) -> AlertDelivery | None:
        with psycopg.connect(self.database_url) as connection:
            row = connection.execute(
                "SELECT alert_id, target, status, attempts, last_error, updated_at FROM alert_deliveries WHERE alert_id = %s AND target = %s",
                (alert_id, target),
            ).fetchone()
        return AlertDelivery(*row) if row else None

    def save(self, delivery: AlertDelivery) -> AlertDelivery:
        with psycopg.connect(self.database_url) as connection:
            row = connection.execute(
                """
                INSERT INTO alert_deliveries (alert_id, target, status, attempts, last_error, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (alert_id, target) DO UPDATE SET
                    status = EXCLUDED.status,
                    attempts = EXCLUDED.attempts,
                    last_error = EXCLUDED.last_error,
                    updated_at = EXCLUDED.updated_at
                RETURNING alert_id, target, status, attempts, last_error, updated_at
                """,
                (delivery.alert_id, delivery.target, delivery.status.value, delivery.attempts, delivery.last_error, delivery.updated_at),
            ).fetchone()
        return AlertDelivery(*row)


class LoggingNotifier:
    target = "log"

    def send(self, alert: Alert) -> None:
        print(json.dumps({"event": "alert_delivery", "target": self.target, "alert_id": str(alert.alert_id)}))


class WebhookNotifier:
    def __init__(self, url: str, timeout_seconds: float = 5.0) -> None:
        self.url = url
        self.target = url
        self.timeout_seconds = timeout_seconds

    def send(self, alert: Alert) -> None:
        body = json.dumps(alert.model_dump(mode="json")).encode("utf-8")
        request = Request(self.url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                if response.status >= 300:
                    raise RuntimeError(f"webhook returned HTTP {response.status}")
        except (HTTPError, URLError, TimeoutError) as error:
            raise RuntimeError(f"webhook delivery failed: {error}") from error


class AlertDeliveryService:
    """Best-effort notification delivery; audit completion never depends on it."""

    def __init__(self, repository: AlertDeliveryRepositoryProtocol, notifiers: list[AlertNotifier]) -> None:
        self.repository = repository
        self.notifiers = notifiers

    def deliver(self, alert: Alert) -> list[AlertDelivery]:
        results: list[AlertDelivery] = []
        for notifier in self.notifiers:
            existing = self.repository.get(alert.alert_id, notifier.target)
            if existing and existing.status == AlertDeliveryStatus.DELIVERED:
                results.append(existing)
                continue
            attempts = existing.attempts if existing else 0
            try:
                notifier.send(alert)
                delivery = AlertDelivery(
                    alert_id=alert.alert_id,
                    target=notifier.target,
                    status=AlertDeliveryStatus.DELIVERED,
                    attempts=attempts + 1,
                    updated_at=datetime.now(timezone.utc),
                )
            except Exception as error:
                delivery = AlertDelivery(
                    alert_id=alert.alert_id,
                    target=notifier.target,
                    status=AlertDeliveryStatus.FAILED,
                    attempts=attempts + 1,
                    last_error=str(error),
                    updated_at=datetime.now(timezone.utc),
                )
            results.append(self.repository.save(delivery))
        return results


def build_alert_delivery_service() -> AlertDeliveryService | None:
    webhook_url = os.getenv("VOICEGUARD_ALERT_WEBHOOK_URL")
    if not webhook_url:
        return None
    repository: AlertDeliveryRepositoryProtocol
    if os.getenv("VOICEGUARD_STORAGE", "memory").casefold() == "postgres":
        repository = PostgresAlertDeliveryRepository(os.environ["DATABASE_URL"])
    else:
        repository = InMemoryAlertDeliveryRepository()
    return AlertDeliveryService(repository, [WebhookNotifier(webhook_url)])
