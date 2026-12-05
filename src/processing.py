import json
import os
from datetime import datetime, timezone
from threading import Lock
from typing import Protocol
from uuid import UUID

import psycopg

from src.schemas import CallInput, ProcessingJob, ProcessingStatus


class ProcessingRepositoryProtocol(Protocol):
    def create_if_absent(self, call: CallInput) -> ProcessingJob: ...

    def get(self, call_id: UUID) -> ProcessingJob | None: ...

    def mark_processing(self, call_id: UUID) -> ProcessingJob: ...

    def mark_completed(self, call_id: UUID) -> ProcessingJob: ...

    def mark_failed(self, call_id: UUID, error: str) -> ProcessingJob: ...


class ProcessingRepository:
    """Thread-safe processing-state store for local development and tests."""

    def __init__(self) -> None:
        self._jobs: dict[UUID, ProcessingJob] = {}
        self._lock = Lock()

    def create_if_absent(self, call: CallInput) -> ProcessingJob:
        with self._lock:
            return self._jobs.setdefault(
                call.call_id,
                ProcessingJob(
                    call_id=call.call_id,
                    status=ProcessingStatus.ACCEPTED,
                    attempts=0,
                    updated_at=datetime.now(timezone.utc),
                ),
            )

    def get(self, call_id: UUID) -> ProcessingJob | None:
        with self._lock:
            return self._jobs.get(call_id)

    def mark_processing(self, call_id: UUID) -> ProcessingJob:
        with self._lock:
            current = self._require(call_id)
            updated = current.model_copy(
                update={
                    "status": ProcessingStatus.PROCESSING,
                    "attempts": current.attempts + 1,
                    "updated_at": datetime.now(timezone.utc),
                }
            )
            self._jobs[call_id] = updated
            return updated

    def mark_completed(self, call_id: UUID) -> ProcessingJob:
        return self._set_terminal(call_id, ProcessingStatus.COMPLETED)

    def mark_failed(self, call_id: UUID, error: str) -> ProcessingJob:
        return self._set_terminal(call_id, ProcessingStatus.FAILED, error)

    def _set_terminal(self, call_id: UUID, status: ProcessingStatus, error: str | None = None) -> ProcessingJob:
        with self._lock:
            current = self._require(call_id)
            updated = current.model_copy(
                update={"status": status, "error": error, "updated_at": datetime.now(timezone.utc)}
            )
            self._jobs[call_id] = updated
            return updated

    def _require(self, call_id: UUID) -> ProcessingJob:
        if call_id not in self._jobs:
            raise KeyError(f"processing job not found: {call_id}")
        return self._jobs[call_id]


class PostgresProcessingRepository:
    """Durable job state shared by the API and worker processes."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def create_if_absent(self, call: CallInput) -> ProcessingJob:
        now = datetime.now(timezone.utc)
        with psycopg.connect(self.database_url) as connection:
            row = connection.execute(
                """
                INSERT INTO processing_jobs (call_id, status, call_payload, updated_at)
                VALUES (%s, %s, %s::jsonb, %s)
                ON CONFLICT (call_id) DO UPDATE SET call_id = EXCLUDED.call_id
                RETURNING status, attempts, error, updated_at
                """,
                (call.call_id, ProcessingStatus.ACCEPTED.value, json.dumps(call.model_dump(mode="json")), now),
            ).fetchone()
        return ProcessingJob(call_id=call.call_id, status=row[0], attempts=row[1], error=row[2], updated_at=row[3])

    def get(self, call_id: UUID) -> ProcessingJob | None:
        with psycopg.connect(self.database_url) as connection:
            row = connection.execute(
                "SELECT status, attempts, error, updated_at FROM processing_jobs WHERE call_id = %s",
                (call_id,),
            ).fetchone()
        return ProcessingJob(call_id=call_id, status=row[0], attempts=row[1], error=row[2], updated_at=row[3]) if row else None

    def mark_processing(self, call_id: UUID) -> ProcessingJob:
        return self._update(call_id, ProcessingStatus.PROCESSING, increment_attempt=True)

    def mark_completed(self, call_id: UUID) -> ProcessingJob:
        return self._update(call_id, ProcessingStatus.COMPLETED)

    def mark_failed(self, call_id: UUID, error: str) -> ProcessingJob:
        return self._update(call_id, ProcessingStatus.FAILED, error=error)

    def _update(self, call_id: UUID, status: ProcessingStatus, increment_attempt: bool = False, error: str | None = None) -> ProcessingJob:
        with psycopg.connect(self.database_url) as connection:
            row = connection.execute(
                """
                UPDATE processing_jobs
                SET status = %s, attempts = attempts + %s, error = %s, updated_at = %s
                WHERE call_id = %s
                RETURNING status, attempts, error, updated_at
                """,
                (status.value, int(increment_attempt), error, datetime.now(timezone.utc), call_id),
            ).fetchone()
        if row is None:
            raise KeyError(f"processing job not found: {call_id}")
        return ProcessingJob(call_id=call_id, status=row[0], attempts=row[1], error=row[2], updated_at=row[3])


def build_processing_repository() -> ProcessingRepositoryProtocol:
    if os.getenv("VOICEGUARD_STORAGE", "memory").casefold() == "postgres":
        return PostgresProcessingRepository(os.environ["DATABASE_URL"])
    return ProcessingRepository()
