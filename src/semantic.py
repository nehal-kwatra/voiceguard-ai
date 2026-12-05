from typing import Protocol

from src.schemas import CallInput, SemanticStatus, Violation


class SemanticDetector(Protocol):
    def detect(self, call: CallInput) -> list[Violation]: ...


class SemanticOutcome:
    def __init__(self, violations: list[Violation], status: SemanticStatus, error: str | None = None) -> None:
        self.violations = violations
        self.status = status
        self.error = error


def run_semantic_detection(detector: SemanticDetector | None, call: CallInput) -> SemanticOutcome:
    if detector is None:
        return SemanticOutcome([], SemanticStatus.NOT_CONFIGURED)
    try:
        return SemanticOutcome(detector.detect(call), SemanticStatus.AVAILABLE)
    except Exception as error:
        # Semantic failure is observable, but it never suppresses deterministic results.
        return SemanticOutcome([], SemanticStatus.UNAVAILABLE, str(error))
