# Problem 4 — AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Nehal Kwatra  
**Institution & Roll Identifier:** Vellore Institute of Technology, Vellore | 23BCE0769  
**GitHub Repository Link:** https://github.com/nehal-kwatra/voiceguard-ai  
**Target Commit Hash:** af5be72d186739c00970a331d7ff23b084bdef1b

## 1. Problem Definition

Autonomous voice agents can produce unsafe, privacy-violating, or misleading responses at high volume. VoiceGuard continuously ingests transcripts and metadata, validates them, evaluates versioned safety policies, verifies processing invariants, assigns explainable risk, stores evidence, and raises retry-safe alerts. It is an audit platform, not a voice agent.

## 2. Solution Approach with Use Case

1. A producer submits a call synchronously or to a Redis Stream.
2. Pydantic normalizes and validates call IDs, timestamps, speakers, sequence numbers, and transcript text.
3. A deterministic policy engine evaluates every message using configurable policy objects and a policy version.
4. The audit service persists one result per `call_id`, links every finding to message evidence, calculates risk, and emits alerts for high/critical findings.
5. A worker retries transient processing failures and records a terminal `completed` or `failed` state.
6. Operators inspect overview metrics, paginated audits, violations, and call-level evidence in the dashboard.

The design uses PostgreSQL for durable constraints and audit history, Redis Streams for decoupled at-least-once work delivery, and deterministic checks independent of semantic/LLM services. Policy definitions are version-controlled JSON configuration, compiled once at startup. This favors correctness and replayability over hiding uncertainty behind an external model.

## 3. User Interface Design

The Next.js dashboard provides overview counts, recent audits, latest violations, risk scores, policy version, semantic status, alerts, and a call-investigation view with evidence excerpts. API documentation is available through FastAPI OpenAPI/Swagger.

## 4. System Architecture & Technical Approach

For each call, policy evaluation produces a set `V` of evidence-backed violations. Risk is `max(weight(v))` capped at 100, with low/medium/high/critical weights of 10/30/60/100. This avoids double-counting repeated evidence while preserving the most severe outcome. Core data structures are typed Pydantic models, version-controlled JSON policy definitions, PostgreSQL rows keyed by `call_id`, and Redis Stream messages containing call IDs. The implementation is Python 3.12/FastAPI with pinned Python and frontend dependencies, digest-pinned container images, and a dependency-aware `/ready` probe.

## 5. Invariants, Concurrency & Edge Conditions

Tests verify idempotent duplicate submission, concurrent retry safety, terminal completion/failure, evidence and policy-version traceability, call isolation, deterministic repeated evaluation, alert deduplication, worker retry exhaustion, and mandatory deterministic checks when semantic detection fails. Adversarial cases include punctuation/case/whitespace variants, unseen safe language, malformed payloads, duplicate messages, and simulated worker interruption with pending-entry recovery. PostgreSQL uniqueness and transactions protect audit and alert writes; Redis remains at-least-once by design.

## 6. Empirical Benchmarks & Performance Metrics

Environment: local Docker Compose development stack, PostgreSQL, Redis, Python 3.12, and the repository’s pinned images. The automated suite reports **31 passed, 1 skipped**. The reproducible one-command demo completed locally in under one minute and verified 7 audit rows, 5 violations, 6 completed calls, and 1 terminal failure. A separate 100-call live measurement observed 100 completed, 0 failed, 7.8075 seconds elapsed, and 12.81 end-to-end calls/second. A 1,000-call in-memory harness observed 0.0355 seconds and 28,173.22 calls/second. These are local observations, not a claim of production capacity for 100,000 daily calls.

## 7. Trade-Off Analysis & Scalability Limits

Durable evidence and unique constraints consume storage and write bandwidth but make audits reproducible. At 10× throughput, likely bottlenecks are PostgreSQL inserts/index contention, Redis consumer lag, and synchronous alert/webhook work. Remediation is partitioned audit tables, batched writes, multiple consumer groups/workers, connection pooling, retention/archive storage, and an asynchronous notification queue. Semantic detection is optional so its outage cannot bypass mandatory controls.

## 8. AI Assistance Audit Log

Construction used OpenAI Codex in VS Code for implementation, test generation, debugging, and documentation. An early generated demonstration path called the synchronous audit API, so it did not prove the required Redis-worker route. I diagnosed this by inspecting the demo flow and worker logs, changed the demo to submit `/v1/calls/queued`, added readiness polling and terminal-state verification, and reran the Compose demonstration successfully. This audit is an example of treating AI output as reviewable code rather than as evidence of correctness.
