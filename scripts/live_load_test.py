"""Measure the queued HTTP path against a running Compose stack.

This is a repeatable development measurement, not a production capacity test.
"""

import argparse
import time
from datetime import datetime, timezone
from uuid import uuid4

import httpx


def build_call() -> dict[str, object]:
    return {
        "call_id": str(uuid4()),
        "started_at": datetime.now(timezone.utc).isoformat(),
        "messages": [{"sequence": 0, "speaker": "user", "text": "Hello"}],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--calls", type=int, default=100)
    parser.add_argument("--timeout-seconds", type=float, default=60.0)
    args = parser.parse_args()
    if args.calls < 1:
        raise ValueError("--calls must be at least 1")

    started = time.perf_counter()
    with httpx.Client(base_url=args.base_url, timeout=10.0) as client:
        call_ids: list[str] = []
        for _ in range(args.calls):
            response = client.post("/v1/calls/queued", json=build_call())
            response.raise_for_status()
            call_ids.append(response.json()["call_id"])

        deadline = time.perf_counter() + args.timeout_seconds
        completed = 0
        failed = 0
        while completed + failed < args.calls and time.perf_counter() < deadline:
            completed = 0
            failed = 0
            for call_id in call_ids:
                status = client.get(f"/v1/calls/{call_id}/status")
                status.raise_for_status()
                state = status.json()["status"]
                completed += state == "completed"
                failed += state == "failed"
            if completed + failed < args.calls:
                time.sleep(0.1)

    elapsed = time.perf_counter() - started
    print({
        "calls_submitted": args.calls,
        "completed": completed,
        "failed": failed,
        "elapsed_seconds": round(elapsed, 4),
        "calls_per_second_end_to_end": round(args.calls / elapsed, 2),
        "measurement_scope": "local Docker Compose development stack",
    })
    if completed != args.calls or failed:
        raise SystemExit("not all calls completed successfully")


if __name__ == "__main__":
    main()
