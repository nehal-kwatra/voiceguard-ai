import os

import psycopg
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from uuid import UUID

from src.audit import AuditService, build_repository
from src.alerts import AlertService, build_alert_repository
from src.analytics import AnalyticsService
from src.delivery import build_alert_delivery_service
from src.policies import PolicyEngine
from src.processing import build_processing_repository
from src.queue import build_queue
from src.schemas import AuditPage, Alert, AnalyticsSummary, AuditResult, CallInput, ProcessingJob, QueuedCallResponse, ViolationPage, ViolationRecord
from src.semantic import ContextualSemanticDetector

app = FastAPI(title="Yubi VoiceGuard", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if origin.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
repository = build_repository()
alert_repository = build_alert_repository()
alert_service = AlertService(alert_repository, build_alert_delivery_service())
audit_service = AuditService(repository, PolicyEngine(), semantic_detector=ContextualSemanticDetector(), alert_service=alert_service)
analytics_service = AnalyticsService(repository)
processing_repository = build_processing_repository()
call_queue = build_queue()


@app.get("/health", tags=["operations"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready", tags=["operations"])
def readiness() -> dict[str, str]:
    """Verify configured dependencies before accepting queued work."""
    try:
        if os.getenv("VOICEGUARD_STORAGE", "memory").casefold() == "postgres":
            with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
                connection.execute("SELECT 1")
        if os.getenv("VOICEGUARD_QUEUE", "memory").casefold() == "redis":
            redis_client = getattr(call_queue, "redis", None)
            if redis_client is None:
                raise RuntimeError("redis queue is not initialized")
            redis_client.ping()
    except Exception as error:
        raise HTTPException(status_code=503, detail={"status": "not_ready", "reason": str(error)}) from error
    return {"status": "ready"}


@app.post("/v1/calls", response_model=AuditResult, status_code=status.HTTP_201_CREATED, tags=["audit"])
def ingest_call(call: CallInput) -> AuditResult:
    return audit_service.process(call)


@app.post("/v1/calls/queued", response_model=QueuedCallResponse, status_code=status.HTTP_202_ACCEPTED, tags=["audit"])
def enqueue_call(call: CallInput) -> QueuedCallResponse:
    job = processing_repository.create_if_absent(call)
    if job.status.value in {"completed", "failed"}:
        return QueuedCallResponse(call_id=call.call_id, status=job.status, stream_id="already-processed")
    stream_id = call_queue.enqueue(call)
    return QueuedCallResponse(call_id=call.call_id, status=job.status, stream_id=stream_id)


@app.get("/v1/calls/{call_id}/status", response_model=ProcessingJob, tags=["audit"])
def get_call_status(call_id: UUID) -> ProcessingJob:
    job = processing_repository.get(call_id)
    if job is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="call processing job not found")
    return job


@app.get("/v1/calls/{call_id}", response_model=AuditResult, tags=["audit"])
def get_call_audit(call_id: UUID) -> AuditResult:
    result = repository.get(call_id)
    if result is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="audit result not found")
    return result


@app.get("/v1/calls/{call_id}/alerts", response_model=list[Alert], tags=["audit"])
def get_call_alerts(call_id: UUID) -> list[Alert]:
    return alert_repository.list_for_call(call_id)


@app.get("/v1/audits", response_model=AuditPage, tags=["analytics"])
def list_audits(offset: int = 0, limit: int = 50) -> AuditPage:
    if offset < 0 or not 1 <= limit <= 100:
        from fastapi import HTTPException

        raise HTTPException(status_code=422, detail="offset must be non-negative and limit must be between 1 and 100")
    items, total = repository.list_page(offset, limit)
    return AuditPage(items=items, offset=offset, limit=limit, total=total)


@app.get("/v1/violations", response_model=ViolationPage, tags=["analytics"])
def list_violations(offset: int = 0, limit: int = 50) -> ViolationPage:
    if offset < 0 or not 1 <= limit <= 100:
        from fastapi import HTTPException

        raise HTTPException(status_code=422, detail="offset must be non-negative and limit must be between 1 and 100")
    records = [
        ViolationRecord(
            call_id=result.call_id,
            code=violation.code,
            severity=violation.severity,
            description=violation.description,
            evidence=violation.evidence,
            policy_version=violation.policy_version,
            processed_at=result.processed_at,
        )
        for result in repository.list_all()
        for violation in result.violations
    ]
    records.sort(key=lambda item: item.processed_at, reverse=True)
    return ViolationPage(items=records[offset : offset + limit], offset=offset, limit=limit, total=len(records))


@app.get("/v1/analytics/summary", response_model=AnalyticsSummary, tags=["analytics"])
def get_analytics_summary() -> AnalyticsSummary:
    return analytics_service.summarize()
