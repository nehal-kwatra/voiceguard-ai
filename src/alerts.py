import json
import os
from datetime import datetime, timezone
from threading import Lock
from typing import Protocol
from uuid import UUID, uuid4

import psycopg

from src.schemas import Alert, AuditResult, ViolationSeverity
from src.delivery import AlertDeliveryService


class AlertRepositoryProtocol(Protocol):
    def save_if_absent(self, alert: Alert) -> Alert: ...

    def list_for_call(self, call_id: UUID) -> list[Alert]: ...


class AlertRepository:
    def __init__(self) -> None:
        self._alerts: dict[tuple[UUID, str], Alert] = {}
        self._lock = Lock()

    def save_if_absent(self, alert: Alert) -> Alert:
        with self._lock:
            key = (alert.call_id, alert.violation_code)
            return self._alerts.setdefault(key, alert)

    def list_for_call(self, call_id: UUID) -> list[Alert]:
        with self._lock:
            return [alert for (stored_call_id, _), alert in self._alerts.items() if stored_call_id == call_id]


class PostgresAlertRepository:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def save_if_absent(self, alert: Alert) -> Alert:
        with psycopg.connect(self.database_url) as connection:
            row = connection.execute(
                """
                INSERT INTO alerts (alert_id, call_id, violation_code, severity, evidence, created_at)
                VALUES (%s, %s, %s, %s, %s::jsonb, %s)
                ON CONFLICT (call_id, violation_code) DO NOTHING
                RETURNING alert_id, call_id, violation_code, severity, evidence, created_at
                """,
                (alert.alert_id, alert.call_id, alert.violation_code, alert.severity.value, json.dumps(alert.model_dump(mode="json")["evidence"]), alert.created_at),
            ).fetchone()
            if row is None:
                row = connection.execute(
                    "SELECT alert_id, call_id, violation_code, severity, evidence, created_at FROM alerts WHERE call_id = %s AND violation_code = %s",
                    (alert.call_id, alert.violation_code),
                ).fetchone()
        if row is None:
            raise RuntimeError("alert disappeared after idempotent insert conflict")
        return Alert(alert_id=row[0], call_id=row[1], violation_code=row[2], severity=row[3], evidence=row[4], created_at=row[5])

    def list_for_call(self, call_id: UUID) -> list[Alert]:
        with psycopg.connect(self.database_url) as connection:
            rows = connection.execute(
                "SELECT alert_id, call_id, violation_code, severity, evidence, created_at FROM alerts WHERE call_id = %s ORDER BY created_at",
                (call_id,),
            ).fetchall()
        return [Alert(alert_id=row[0], call_id=row[1], violation_code=row[2], severity=row[3], evidence=row[4], created_at=row[5]) for row in rows]


class AlertService:
    def __init__(self, repository: AlertRepositoryProtocol, delivery_service: AlertDeliveryService | None = None) -> None:
        self.repository = repository
        self.delivery_service = delivery_service

    def emit_for_result(self, result: AuditResult) -> list[Alert]:
        alerts: list[Alert] = []
        for violation in result.violations:
            if violation.severity not in {ViolationSeverity.HIGH, ViolationSeverity.CRITICAL}:
                continue
            alert = self.repository.save_if_absent(
                Alert(
                    alert_id=uuid4(),
                    call_id=result.call_id,
                    violation_code=violation.code,
                    severity=violation.severity,
                    evidence=violation.evidence,
                    created_at=datetime.now(timezone.utc),
                )
            )
            alerts.append(alert)
            if self.delivery_service is not None:
                self.delivery_service.deliver(alert)
        return alerts


def build_alert_repository() -> AlertRepositoryProtocol:
    if os.getenv("VOICEGUARD_STORAGE", "memory").casefold() == "postgres":
        return PostgresAlertRepository(os.environ["DATABASE_URL"])
    return AlertRepository()
