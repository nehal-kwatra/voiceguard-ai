# Problem 4 - AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Nehal Kwatra  
**Institution & Roll Identifier:** Vellore Institute of Technology, Vellore | 23BCE0769  
**GitHub Repository Link:** https://github.com/nehal-kwatra/voiceguard-ai  
**Target Commit Hash:** eeaed8ba739af57469344330b9d60c352ecbcc70

## 1. Problem Definition

Autonomous voice agents can produce unsafe, privacy-violating, or misleading responses at high volume. VoiceGuard continuously ingests transcripts and metadata, validates them, evaluates versioned safety policies, verifies processing invariants, assigns explainable risk, stores evidence, and raises retry-safe alerts. It is an audit platform, not a voice agent.

## 2. Solution Approach with Use Case

1. A producer submits a call synchronously or to a Redis Stream.
2. Pydantic validates IDs, timestamps, speakers, sequence numbers, and transcript text.
3. Deterministic policies evaluate every message using versioned JSON configuration.
4. A local contextual detector evaluates ordered multi-turn interactions, such as user refusal followed by agent pressure.
5. The audit service persists one result per `call_id`, links findings to evidence, calculates risk, and emits high/critical alerts.
6. A worker retries transient failures and records terminal `completed` or `failed` state. Operators use the dashboard and API for investigation.

PostgreSQL supplies durable constraints and audit history; Redis Streams supplies at-least-once work delivery. Deterministic checks execute independently of semantic detection and external services.

## 3. User Interface Design

The Next.js dashboard provides overview metrics, recent audits, violations, risk scores, policy and semantic status, alerts, and call-level evidence. FastAPI exposes generated OpenAPI/Swagger documentation.

## 4. System Architecture & Technical Approach

For each call, policy evaluation produces evidence-backed violations `V`. Risk is `max(weight(v))`, capped at 100, with low/medium/high/critical weights 10/30/60/100. This preserves the worst outcome without double-counting repeated evidence. Typed Pydantic models, immutable compiled rules, PostgreSQL rows keyed by `call_id`, and Redis Stream messages provide clear ownership and replay boundaries. Python dependencies are hash-pinned and container images are digest-pinned.

## 5. Invariants, Concurrency & Edge Conditions

Tests verify idempotency, concurrent retry safety, terminal processing state, evidence and policy-version traceability, call isolation, deterministic repeated evaluation, contextual refusal/pressure detection, alert deduplication, worker retry exhaustion, and deterministic-policy execution when semantic detection fails. Adversarial cases include punctuation/case/whitespace variants, unseen safe language, malformed payloads, duplicate messages, and simulated worker interruption with pending-entry recovery. PostgreSQL uniqueness and transactions protect audit and alert writes; Redis is explicitly at-least-once.

## 6. Empirical Benchmarks & Performance Metrics

Environment: local Docker Compose development stack with PostgreSQL, Redis, Python 3.12, and pinned images. The suite reports **32 passed, 1 skipped**. Hash enforcement passed with `pip install --dry-run --require-hashes -r requirements.lock`. The one-command demo previously completed locally in under one minute and verified 7 audit rows, 5 violations, 6 completed calls, and 1 terminal failure. A separate 100-call measurement observed 100 completed, 0 failed, 7.8075 seconds, and 12.81 end-to-end calls/second. These are local observations, not a production capacity claim for 100,000 daily calls.

## 7. Trade-Off Analysis & Scalability Limits

Durable evidence and unique constraints consume storage and write bandwidth but make audits reproducible. At 10x throughput, likely bottlenecks are PostgreSQL inserts/index contention, Redis consumer lag, and synchronous alert/webhook work. Remediation is partitioned audit tables, batched writes, multiple consumer groups/workers, connection pooling, retention/archive storage, and asynchronous notification delivery. The contextual detector is optional in deployment, and its outage cannot bypass mandatory deterministic controls.

## 8. AI Assistance Audit Log

Construction used OpenAI Codex in VS Code for implementation, test generation, debugging, and documentation. An early generated demo called the synchronous API, so it did not prove the Redis-worker route. I diagnosed this by inspecting the flow and worker logs, changed the demo to use `/v1/calls/queued`, added readiness polling and terminal-state verification, and reran the demonstration successfully. This illustrates that AI output was reviewed and tested rather than treated as correctness evidence.
