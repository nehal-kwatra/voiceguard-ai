# Yubi VoiceGuard

Yubi VoiceGuard is an auditing and verification platform for autonomous voice-agent conversations. Phase 8 provides synchronous and Redis Streams-backed call ingestion, a bounded-retry audit worker, pending-entry recovery, PostgreSQL persistence, retry-safe alerting, optional webhook delivery, analytics aggregation, dashboard read APIs, explicit processing states, configurable deterministic policies, explainable audit results, an overview dashboard, dedicated audit and violation review pages, and invariant-focused tests.

## Run the demonstration

For local development and tests:

```powershell
python -m venv .venv
.venv\\Scripts\\python.exe -m pip install --require-hashes -r requirements-dev.lock
.venv\\Scripts\\python.exe -m pytest
.venv\\Scripts\\python.exe -m uvicorn src.main:app --reload
```

## One-command evaluation routine

The evaluator can build, start, seed, process, and verify the complete sample workload with one command:

```powershell
docker compose up --build --abort-on-container-exit --exit-code-from demo demo worker frontend
```

The `demo` service waits for the API, resets only the local demonstration tables, submits six real calls through the API, adds one explicit terminal-failure fixture, verifies aggregate counts, and exits with a non-zero code if verification fails. The command is designed to complete within three minutes on a normal development machine; the actual duration is printed by Docker and must be measured in the evaluation environment.

Docker Compose starts the Next.js dashboard, API, PostgreSQL, Redis, and an audit worker. The Compose API publishes queued calls to Redis Streams, and the worker persists processing state and audit results in PostgreSQL. Local tests default to thread-safe in-memory repositories and queues.

Open `http://localhost:8000/docs` for the generated Swagger documentation. `/health` is a liveness check; `/ready` verifies configured PostgreSQL and Redis dependencies.
Open `http://localhost:3000` for the VoiceGuard dashboard.
The dashboard routes are `/` for overview, `/audits` for audit history, `/violations` for evidence-linked violation review, and `/calls/{call_id}` for call investigation.

To replace the local database with the curated mixed dashboard demonstration data:

```powershell
.venv\\Scripts\\python.exe scripts/seed_dashboard_demo.py --reset
```

This seeds clean, medium, high, critical, multi-violation, and terminal-failure examples. The `--reset` flag is intentionally required because it replaces local demo rows.

To exercise the sample call after starting the API:

```powershell
$body = Get-Content sample_data/demo_call.json -Raw
Invoke-RestMethod -Method Post -Uri http://localhost:8000/v1/calls -ContentType 'application/json' -Body $body
```

## Scope and limitations

The deterministic policy engine is configured in `policies/default.json`; contextual semantic detection is implemented locally in `policies/semantic.json` and `src/semantic.py` as a deterministic multi-turn detector. Both configurations can be replaced with environment variables. No external LLM or API key is required. PostgreSQL persistence and the Redis Streams worker pipeline are implemented. The live Compose path has been validated with the sample call. No production throughput claim is made.

## Validation guarantees

- Duplicate `call_id` values cannot create duplicate audit rows because PostgreSQL uses `call_id` as the primary key.
- Retried writes use `INSERT ... ON CONFLICT DO NOTHING` and return the existing audit result.
- Duplicate queued submissions for a completed call return `already-processed` without creating a second processing job.
- Audit results preserve policy version, risk score, violations, evidence, and processing timestamp in JSONB.
- Deterministic checks execute independently of semantic detection or external AI services.
- Processing states are explicit: `accepted`, `processing`, `completed`, or `failed`.
- Worker failures are retried up to a bounded maximum; exhausted retries become terminal failures with an error message.
- Concurrent in-memory retries, queue completion, and terminal worker failure are covered by tests.
- High and critical violations create deduplicated alert records keyed by `(call_id, violation_code)`.
- Alert records preserve supporting evidence and can be queried through `GET /v1/calls/{call_id}/alerts`.
- Contextual semantic detection is local, deterministic, evidence-linked, and explicitly reports `available` or `unavailable`.
- Semantic detector failures never suppress mandatory deterministic policy checks.
- Abandoned Redis stream entries can be reclaimed after 60 seconds of consumer inactivity.
- `GET /v1/analytics/summary` exposes observed aggregate audit metrics.

## Asynchronous API

Use `POST /v1/calls/queued` to enqueue a validated call. It returns `202 Accepted` with a stream identifier. Poll `GET /v1/calls/{call_id}/status` for the processing state. The existing `POST /v1/calls` endpoint remains synchronous for local demonstrations and compatibility.

## Optional live validation

Phase 7 includes an opt-in live PostgreSQL/Redis integration test covering worker recovery, duplicate audit protection, and duplicate alert protection. Start the Compose stack, then run:

```powershell
docker compose up --build -d
$env:VOICEGUARD_LIVE_INTEGRATION = "1"
$env:DATABASE_URL = "postgresql://voiceguard:voiceguard@localhost:5432/voiceguard"
$env:REDIS_URL = "redis://localhost:6379/0"
pytest tests/integration/test_live_services.py -q
```

For a documented local end-to-end measurement against the running API and worker:

```powershell
python scripts/live_load_test.py --calls 100
```

These measurements are local development observations only; they are not production capacity claims. Set `VOICEGUARD_ALERT_WEBHOOK_URL` to enable the optional retry-safe webhook notifier. If unset, deterministic auditing and database alert creation continue without an external notifier.

Latest observed local Compose measurement: 100 calls submitted, 100 completed, 0 failed, 7.8075 seconds end-to-end, and 12.81 calls per second. This result is workload- and machine-specific and is not a production capacity claim.
