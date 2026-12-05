import os
from dataclasses import dataclass
from queue import Empty, Queue
from typing import Protocol

from redis import Redis

from src.schemas import CallInput


@dataclass(frozen=True)
class QueueMessage:
    stream_id: str
    call: CallInput
    attempts: int = 0


class CallQueueProtocol(Protocol):
    def enqueue(self, call: CallInput, attempts: int = 0) -> str: ...

    def poll(self) -> QueueMessage | None: ...

    def acknowledge(self, stream_id: str) -> None: ...

    def reclaim_pending(self) -> QueueMessage | None: ...


class InMemoryCallQueue:
    def __init__(self) -> None:
        self._queue: Queue[QueueMessage] = Queue()
        self._next_id = 0

    def enqueue(self, call: CallInput, attempts: int = 0) -> str:
        self._next_id += 1
        stream_id = f"memory-{self._next_id}"
        self._queue.put(QueueMessage(stream_id, call, attempts))
        return stream_id

    def poll(self) -> QueueMessage | None:
        try:
            return self._queue.get_nowait()
        except Empty:
            return None

    def acknowledge(self, stream_id: str) -> None:
        return None

    def reclaim_pending(self) -> QueueMessage | None:
        return None


class RedisStreamQueue:
    def __init__(
        self,
        redis_url: str,
        stream: str = "voiceguard.calls",
        group: str = "voiceguard-workers",
        consumer: str = "worker-1",
        reclaim_idle_ms: int = 60_000,
    ) -> None:
        self.redis = Redis.from_url(redis_url, decode_responses=True)
        self.stream = stream
        self.group = group
        self.consumer = consumer
        self.reclaim_idle_ms = reclaim_idle_ms
        try:
            self.redis.xgroup_create(self.stream, self.group, id="0", mkstream=True)
        except Exception as error:
            if "BUSYGROUP" not in str(error):
                raise

    def enqueue(self, call: CallInput, attempts: int = 0) -> str:
        return str(self.redis.xadd(self.stream, {"payload": call.model_dump_json(), "attempts": str(attempts)}))

    def poll(self) -> QueueMessage | None:
        records = self.redis.xreadgroup(self.group, self.consumer, {self.stream: ">"}, count=1, block=1000)
        if not records:
            return None
        _, messages = records[0]
        stream_id, fields = messages[0]
        return QueueMessage(stream_id, CallInput.model_validate_json(fields["payload"]), int(fields.get("attempts", 0)))

    def reclaim_pending(self) -> QueueMessage | None:
        result = self.redis.xautoclaim(
            self.stream,
            self.group,
            self.consumer,
            min_idle_time=self.reclaim_idle_ms,
            start_id="0-0",
            count=1,
        )
        messages = result[1]
        if not messages:
            return None
        stream_id, fields = messages[0]
        return QueueMessage(stream_id, CallInput.model_validate_json(fields["payload"]), int(fields.get("attempts", 0)))

    def acknowledge(self, stream_id: str) -> None:
        self.redis.xack(self.stream, self.group, stream_id)


def build_queue() -> CallQueueProtocol:
    if os.getenv("VOICEGUARD_QUEUE", "memory").casefold() == "redis":
        return RedisStreamQueue(os.environ["REDIS_URL"], consumer=os.getenv("VOICEGUARD_CONSUMER", "worker-1"))
    return InMemoryCallQueue()
