"""Small local measurement harness; it reports observed results and makes no capacity claim."""

import argparse
import time
from datetime import datetime, timezone
from uuid import uuid4

from src.audit import AuditRepository, AuditService
from src.policies import PolicyEngine
from src.schemas import CallInput, Speaker, TranscriptMessage


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--calls", type=int, default=1000)
    args = parser.parse_args()
    service = AuditService(AuditRepository(), PolicyEngine())
    started = time.perf_counter()
    for _ in range(args.calls):
        service.process(
            CallInput(
                call_id=uuid4(),
                started_at=datetime.now(timezone.utc),
                messages=[TranscriptMessage(sequence=0, speaker=Speaker.USER, text="Hello")],
            )
        )
    elapsed = time.perf_counter() - started
    print({"calls": args.calls, "elapsed_seconds": round(elapsed, 4), "calls_per_second": round(args.calls / elapsed, 2)})


if __name__ == "__main__":
    main()
