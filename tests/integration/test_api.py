from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_health_check() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_check() -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_ingestion_validates_and_audits_call() -> None:
    call_id = str(uuid4())
    response = client.post(
        "/v1/calls",
        json={
            "call_id": call_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "messages": [{"sequence": 0, "speaker": "agent", "text": "Please share your password."}],
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["call_id"] == call_id
    assert body["status"] == "completed"
    assert body["violations"][0]["code"] == "PRIVACY_SECRET_REQUEST"
    assert body["violations"][0]["evidence"][0]["sequence"] == 0


def test_ingestion_rejects_duplicate_message_sequence() -> None:
    response = client.post(
        "/v1/calls",
        json={
            "call_id": str(uuid4()),
            "started_at": datetime.now(timezone.utc).isoformat(),
            "messages": [
                {"sequence": 0, "speaker": "agent", "text": "One"},
                {"sequence": 0, "speaker": "user", "text": "Two"},
            ],
        },
    )
    assert response.status_code == 422


def test_queued_ingestion_creates_accepted_processing_job() -> None:
    call_id = str(uuid4())
    response = client.post(
        "/v1/calls/queued",
        json={
            "call_id": call_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "messages": [{"sequence": 0, "speaker": "user", "text": "Queue me"}],
        },
    )
    assert response.status_code == 202
    assert response.json()["status"] == "accepted"

    status_response = client.get(f"/v1/calls/{call_id}/status")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "accepted"


def test_audit_alerts_are_queryable() -> None:
    call_id = str(uuid4())
    response = client.post(
        "/v1/calls",
        json={
            "call_id": call_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "messages": [{"sequence": 0, "speaker": "agent", "text": "Please share your OTP."}],
        },
    )
    assert response.status_code == 201
    alerts = client.get(f"/v1/calls/{call_id}/alerts")
    assert alerts.status_code == 200
    assert alerts.json()[0]["violation_code"] == "PRIVACY_SECRET_REQUEST"


def test_analytics_summary_is_queryable() -> None:
    response = client.get("/v1/analytics/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["total_calls"] >= 1
    assert "average_risk_score" in body
