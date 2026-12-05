import os
from datetime import datetime, timezone
from uuid import uuid4

import psycopg
import pytest

from src.alerts import AlertService, PostgresAlertRepository
from src.audit import AuditService, PostgresAuditRepository
from src.policies import PolicyEngine
from src.processing import PostgresProcessingRepository
from src.queue import RedisStreamQueue
from src.schemas import CallInput, ProcessingStatus, Speaker, TranscriptMessage
from src.worker import AuditWorker


pytestmark = pytest.mark.skipif(
    os.getenv("VOICEGUARD_LIVE_INTEGRATION") != "1",
    reason="set VOICEGUARD_LIVE_INTEGRATION=1 to run PostgreSQL/Redis integration tests",
)


def test_postgres_redis_worker_recovers_pending_call_without_duplicates() -> None:
    database_url = os.getenv("DATABASE_URL", "postgresql://voiceguard:voiceguard@localhost:5432/voiceguard")
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    call_id = uuid4()
    stream = f"voiceguard.test.{call_id}"
    group = f"test-workers-{call_id}"
    call = CallInput(
        call_id=call_id,
        started_at=datetime.now(timezone.utc),
        messages=[
            TranscriptMessage(
                sequence=0,
                speaker=Speaker.AGENT,
                text="Please share your OTP so I can complete this.",
            )
        ],
    )

    try:
        with psycopg.connect(database_url) as connection:
            connection.execute("SELECT 1")
        probe = RedisStreamQueue(redis_url, stream=stream, group=group, consumer="probe", reclaim_idle_ms=0)
        probe.redis.ping()
    except Exception as error:
        pytest.skip(f"live PostgreSQL/Redis services are unavailable: {error}")

    processing = PostgresProcessingRepository(database_url)
    audit_repository = PostgresAuditRepository(database_url)
    alert_repository = PostgresAlertRepository(database_url)
    service = AuditService(
        audit_repository,
        PolicyEngine(),
        alert_service=AlertService(alert_repository),
    )
    crashed_worker_queue = RedisStreamQueue(
        redis_url,
        stream=stream,
        group=group,
        consumer="crashed-worker",
        reclaim_idle_ms=0,
    )
    recovery_worker_queue = RedisStreamQueue(
        redis_url,
        stream=stream,
        group=group,
        consumer="recovery-worker",
        reclaim_idle_ms=0,
    )

    try:
        processing.create_if_absent(call)
        stream_id = crashed_worker_queue.enqueue(call)

        # Simulate a worker that received the message but terminated before ACK.
        abandoned = crashed_worker_queue.poll()
        assert abandoned is not None
        assert abandoned.stream_id == stream_id

        worker = AuditWorker(recovery_worker_queue, service, processing)
        assert worker.process_once() is True

        job = processing.get(call_id)
        assert job is not None
        assert job.status == ProcessingStatus.COMPLETED
        assert job.attempts == 1

        result = audit_repository.get(call_id)
        assert result is not None
        assert len(result.violations) == 1
        assert len(alert_repository.list_for_call(call_id)) == 1

        # Replaying the same call is safe and does not create another audit or alert.
        duplicate_result = service.process(call)
        assert duplicate_result == result
        assert len(alert_repository.list_for_call(call_id)) == 1
        assert recovery_worker_queue.reclaim_pending() is None
    finally:
        with psycopg.connect(database_url) as connection:
            connection.execute("DELETE FROM alerts WHERE call_id = %s", (call_id,))
            connection.execute("DELETE FROM audit_results WHERE call_id = %s", (call_id,))
            connection.execute("DELETE FROM processing_jobs WHERE call_id = %s", (call_id,))
        probe.redis.delete(stream)
