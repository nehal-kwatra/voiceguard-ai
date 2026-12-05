"""Architecture boundary notes.

The deterministic audit path is intentionally independent of semantic detection,
external AI services, PostgreSQL, and Redis. Semantic detection is optional;
its failure is recorded and cannot suppress deterministic policy results.
"""


class SemanticDetector:
    """Extension point for contextual checks; no external model is invoked yet."""

    def detect(self, transcript: str) -> list[object]:
        return []
