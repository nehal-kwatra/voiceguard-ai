from src.schemas import Violation, ViolationSeverity


_WEIGHTS = {
    ViolationSeverity.LOW: 10,
    ViolationSeverity.MEDIUM: 30,
    ViolationSeverity.HIGH: 60,
    ViolationSeverity.CRITICAL: 100,
}


def calculate_risk_score(violations: list[Violation]) -> int:
    return min(100, max((_WEIGHTS[violation.severity] for violation in violations), default=0))
