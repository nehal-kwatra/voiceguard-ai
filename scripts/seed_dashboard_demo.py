"""Replace the local database with a small, representative dashboard dataset."""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import UUID

import psycopg


ROOT = Path(__file__).resolve().parents[1]
CALLS_PATH = ROOT / "sample_data" / "dashboard_demo_calls.json"


def post_call(base_url: str, payload: dict) -> None:
    request = Request(
        f"{base_url.rstrip('/')}/v1/calls",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=15) as response:
        if response.status not in {200, 201}:
            raise RuntimeError(f"call {payload['call_id']} returned HTTP {response.status}")


def wait_for_api(base_url: str) -> None:
    for _ in range(20):
        try:
            with urlopen(f"{base_url.rstrip('/')}/health", timeout=3) as response:
                if response.status == 200:
                    return
        except (OSError, URLError):
            time.sleep(1)
    raise RuntimeError(f"API did not become ready at {base_url}")


def reset_database(database_url: str) -> None:
    with psycopg.connect(database_url) as connection:
        connection.execute("TRUNCATE TABLE alert_deliveries, alerts, audit_results, processing_jobs")


def insert_failed_fixture(database_url: str) -> None:
    call_id = UUID("20000000-0000-4000-8000-000000000007")
    processed_at = datetime.now(timezone.utc)
    result = {
        "call_id": str(call_id),
        "status": "failed",
        "policy_version": "2026-01",
        "risk_score": 0,
        "violations": [],
        "processed_at": processed_at.isoformat(),
        "semantic_status": "unavailable",
        "semantic_error": "Demo worker timeout fixture",
    }
    with psycopg.connect(database_url) as connection:
        connection.execute(
            """
            INSERT INTO audit_results (call_id, status, policy_version, risk_score, result, processed_at)
            VALUES (%s, 'failed', '2026-01', 0, %s::jsonb, %s)
            """,
            (call_id, json.dumps(result), processed_at),
        )
        connection.execute(
            """
            INSERT INTO processing_jobs (call_id, status, call_payload, attempts, error, updated_at)
            VALUES (%s, 'failed', %s::jsonb, 3, 'Demo worker timeout fixture', %s)
            """,
            (call_id, json.dumps({"call_id": str(call_id), "scenario": "worker-timeout"}), processed_at),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="delete existing local demo rows before seeding")
    parser.add_argument("--base-url", default=os.getenv("VOICEGUARD_API_URL", "http://localhost:8000"))
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", "postgresql://voiceguard:voiceguard@localhost:5432/voiceguard"))
    args = parser.parse_args()
    if not args.reset:
        raise SystemExit("Refusing to modify data without --reset. Use --reset for the local demo database.")

    calls = json.loads(CALLS_PATH.read_text(encoding="utf-8"))
    reset_database(args.database_url)
    wait_for_api(args.base_url)
    for call in calls:
        post_call(args.base_url, call)
    insert_failed_fixture(args.database_url)
    print(f"Seeded {len(calls)} completed audits and 1 failed audit fixture.")
    print("Open http://localhost:3000 to view the mixed dashboard dataset.")


if __name__ == "__main__":
    main()
