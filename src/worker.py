import os

from src.audit import AuditService, build_repository
from src.alerts import AlertService, build_alert_repository
from src.delivery import build_alert_delivery_service
from src.policies import PolicyEngine
from src.processing import build_processing_repository
from src.queue import CallQueueProtocol, QueueMessage, build_queue
from src.semantic import ContextualSemanticDetector


class AuditWorker:
    def __init__(self, queue: CallQueueProtocol, service: AuditService, processing_repository, max_attempts: int = 3) -> None:
        self.queue = queue
        self.service = service
        self.processing_repository = processing_repository
        self.max_attempts = max_attempts

    def process_once(self) -> bool:
        message = self.queue.reclaim_pending() or self.queue.poll()
        if message is None:
            return False
        self._process_message(message)
        return True

    def _process_message(self, message: QueueMessage) -> None:
        self.processing_repository.mark_processing(message.call.call_id)
        try:
            self.service.process(message.call)
        except Exception as error:
            next_attempt = message.attempts + 1
            if next_attempt >= self.max_attempts:
                self.processing_repository.mark_failed(message.call.call_id, str(error))
                self.queue.acknowledge(message.stream_id)
            else:
                self.queue.enqueue(message.call, attempts=next_attempt)
                self.queue.acknowledge(message.stream_id)
            return
        self.processing_repository.mark_completed(message.call.call_id)
        self.queue.acknowledge(message.stream_id)


def run() -> None:
    worker = AuditWorker(
        build_queue(),
        AuditService(
            build_repository(),
            PolicyEngine(),
            semantic_detector=ContextualSemanticDetector(),
            alert_service=AlertService(build_alert_repository(), build_alert_delivery_service()),
        ),
        build_processing_repository(),
    )
    while True:
        worker.process_once()


if __name__ == "__main__":
    run()
