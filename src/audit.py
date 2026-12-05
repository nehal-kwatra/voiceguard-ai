import json
import os
from datetime import datetime, timezone
from threading import Lock
from typing import Protocol
from uuid import UUID

import psycopg

from src.policies import PolicyEngine
from src.risk import calculate_risk_score
from src.alerts import AlertService
from src.schemas import AuditResult, CallInput, CallStatus, SemanticStatus
from src.semantic import SemanticDetector, run_semantic_detection


class AuditRepositoryProtocol(Protocol):
    def get(self, call_id: UUID) -> AuditResult | None: ...

    def save_if_absent(self, result: AuditResult) -> AuditResult: ...

    def list_all(self) -> list[AuditResult]: ...

    def list_page(self, offset: int, limit: int) -> tuple[list[AuditResult], int]: ...


class AuditRepository:
    """Thread-safe repository used by local development and unit tests."""

    def __init__(self) -> None:
        self._results: dict[UUID, AuditResult] = {}
        self._lock = Lock()

    def get(self, call_id: UUID) -> AuditResult | None:
        with self._lock:
            return self._results.get(call_id)

    def save_if_absent(self, result: AuditResult) -> AuditResult:
        with self._lock:
            return self._results.setdefault(result.call_id, result)

    def count(self) -> int:
        with self._lock:
            return len(self._results)

    def list_all(self) -> list[AuditResult]:
        with self._lock:
            return list(self._results.values())

    def list_page(self, offset: int, limit: int) -> tuple[list[AuditResult], int]:
        with self._lock:
            results = sorted(self._results.values(), key=lambda item: item.processed_at, reverse=True)
            return results[offset : offset + limit], len(results)


class PostgresAuditRepository:
    """Durable repository using the database primary key for idempotency."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def get(self, call_id: UUID) -> AuditResult | None:
        with psycopg.connect(self.database_url) as connection:
            row = connection.execute(
                "SELECT result FROM audit_results WHERE call_id = %s",
                (call_id,),
            ).fetchone()
        return AuditResult.model_validate(row[0]) if row else None

    def save_if_absent(self, result: AuditResult) -> AuditResult:
        payload = result.model_dump(mode="json")
        with psycopg.connect(self.database_url) as connection:
            inserted = connection.execute(
                """
                INSERT INTO audit_results
                    (call_id, status, policy_version, risk_score, result, processed_at)
                VALUES (%s, %s, %s, %s, %s::jsonb, %s)
                ON CONFLICT (call_id) DO NOTHING
                RETURNING result
                """,
                (
                    result.call_id,
                    result.status.value,
                    result.policy_version,
                    result.risk_score,
                    json.dumps(payload),
                    result.processed_at,
                ),
            ).fetchone()
            if inserted:
                return AuditResult.model_validate(inserted[0])

            existing = connection.execute(
                "SELECT result FROM audit_results WHERE call_id = %s",
                (result.call_id,),
            ).fetchone()
        if existing is None:
            raise RuntimeError("audit result disappeared after idempotent insert conflict")
        return AuditResult.model_validate(existing[0])

    def list_all(self) -> list[AuditResult]:
        with psycopg.connect(self.database_url) as connection:
            rows = connection.execute("SELECT result FROM audit_results ORDER BY processed_at").fetchall()
        return [AuditResult.model_validate(row[0]) for row in rows]

    def list_page(self, offset: int, limit: int) -> tuple[list[AuditResult], int]:
        with psycopg.connect(self.database_url) as connection:
            rows = connection.execute(
                "SELECT result FROM audit_results ORDER BY processed_at DESC OFFSET %s LIMIT %s",
                (offset, limit),
            ).fetchall()
            total = connection.execute("SELECT COUNT(*) FROM audit_results").fetchone()[0]
        return [AuditResult.model_validate(row[0]) for row in rows], total


class AuditService:
    def __init__(
        self,
        repository: AuditRepositoryProtocol,
        policy_engine: PolicyEngine,
        semantic_detector: SemanticDetector | None = None,
        alert_service: AlertService | None = None,
    ) -> None:
        self.repository = repository
        self.policy_engine = policy_engine
        self.semantic_detector = semantic_detector
        self.alert_service = alert_service

    def process(self, call: CallInput) -> AuditResult:
        existing = self.repository.get(call.call_id)
        if existing is not None:
            if self.alert_service is not None:
                self.alert_service.emit_for_result(existing)
            return existing

        # Mandatory deterministic checks run before optional semantic detection.
        violations = self.policy_engine.evaluate(call)
        semantic = run_semantic_detection(self.semantic_detector, call)
        semantic_violations = semantic.violations
        result = AuditResult(
            call_id=call.call_id,
            status=CallStatus.COMPLETED,
            policy_version=self.policy_engine.policy_version,
            risk_score=calculate_risk_score(violations + semantic_violations),
            violations=violations + semantic_violations,
            processed_at=datetime.now(timezone.utc),
            semantic_status=semantic.status,
            semantic_error=semantic.error,
        )
        saved = self.repository.save_if_absent(result)
        if self.alert_service is not None:
            self.alert_service.emit_for_result(saved)
        return saved


def build_repository() -> AuditRepositoryProtocol:
    if os.getenv("VOICEGUARD_STORAGE", "memory").casefold() == "postgres":
        return PostgresAuditRepository(os.environ["DATABASE_URL"])
    return AuditRepository()
