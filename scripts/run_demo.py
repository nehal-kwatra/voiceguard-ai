"""Run the deterministic end-to-end Compose demonstration and verify its result."""

from __future__ import annotations

import json
import os
import time
from urllib.request import urlopen
from urllib.request import Request

from seed_dashboard_demo import CALLS_PATH, insert_failed_fixture, reset_database, wait_for_api


def get_json(url: str) -> dict:
    with urlopen(url, timeout=15) as response:
        return json.loads(response.read())


def enqueue_call(api_url: str, payload: dict) -> str:
    request = Request(
        f"{api_url}/v1/calls/queued",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=15) as response:
        if response.status != 202:
            raise RuntimeError(f"queue submission returned HTTP {response.status}")
        return json.loads(response.read())["call_id"]


def wait_for_terminal_states(api_url: str, call_ids: list[str]) -> None:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        states = [get_json(f"{api_url}/v1/calls/{call_id}/status")["status"] for call_id in call_ids]
        if all(state in {"completed", "failed"} for state in states):
            if any(state != "completed" for state in states):
                raise SystemExit(f"worker verification failed: {states}")
            return
        time.sleep(0.25)
    raise SystemExit("worker verification timed out before all calls reached terminal state")


def main() -> None:
    api_url = os.getenv("VOICEGUARD_API_URL", "http://api:8000").rstrip("/")
    database_url = os.getenv("DATABASE_URL", "postgresql://voiceguard:voiceguard@postgres:5432/voiceguard")
    calls = json.loads(CALLS_PATH.read_text(encoding="utf-8"))

    wait_for_api(api_url)
    reset_database(database_url)
    call_ids = [enqueue_call(api_url, call) for call in calls]
    wait_for_terminal_states(api_url, call_ids)
    insert_failed_fixture(database_url)

    summary = get_json(f"{api_url}/v1/analytics/summary")
    audits = get_json(f"{api_url}/v1/audits?limit=100")
    violations = get_json(f"{api_url}/v1/violations?limit=100")
    expected = {"total_calls": 7, "completed_calls": 6, "failed_calls": 1, "total_violations": 5}
    actual = {key: summary[key] for key in expected}
    if actual != expected or audits["total"] != 7 or violations["total"] != 5:
        raise SystemExit(f"demo verification failed: {json.dumps({'summary': summary, 'audits': audits['total'], 'violations': violations['total']})}")

    print(json.dumps({"status": "PASS", "worker_path": "redis_streams", "summary": summary, "audit_rows": audits["total"], "violation_rows": violations["total"]}, indent=2))


if __name__ == "__main__":
    main()
