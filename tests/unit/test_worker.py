from datetime import datetime, timezone
from uuid import uuid4

from src.audit import AuditRepository, AuditService
from src.policies import PolicyEngine
from src.processing import ProcessingRepository
from src.queue import InMemoryCallQueue
from src.schemas import CallInput, Speaker, ProcessingStatus, TranscriptMessage
from src.worker import AuditWorker


def make_call() -> CallInput:
    return CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.USER, text="Hello")],
    )


def test_worker_completes_queued_call_and_acknowledges_it() -> None:
    call = make_call()
    queue = InMemoryCallQueue()
    processing = ProcessingRepository()
    processing.create_if_absent(call)
    queue.enqueue(call)
    worker = AuditWorker(queue, AuditService(AuditRepository(), PolicyEngine()), processing)

    assert worker.process_once() is True
    assert processing.get(call.call_id).status == ProcessingStatus.COMPLETED
    assert worker.process_once() is False


class AlwaysFailingService:
    def process(self, call: CallInput):
        raise RuntimeError("simulated audit failure")


def test_worker_retries_then_marks_terminal_failure() -> None:
    call = make_call()
    queue = InMemoryCallQueue()
    processing = ProcessingRepository()
    processing.create_if_absent(call)
    queue.enqueue(call)
    worker = AuditWorker(queue, AlwaysFailingService(), processing, max_attempts=2)

    assert worker.process_once() is True
    assert processing.get(call.call_id).status == ProcessingStatus.PROCESSING
    assert worker.process_once() is True
    job = processing.get(call.call_id)
    assert job.status == ProcessingStatus.FAILED
    assert job.attempts == 2
    assert job.error == "simulated audit failure"
