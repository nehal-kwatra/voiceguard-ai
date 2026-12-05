from src.schemas import AnalyticsSummary, AuditResult, ViolationSeverity


class AnalyticsService:
    def __init__(self, repository) -> None:
        self.repository = repository

    def summarize(self) -> AnalyticsSummary:
        results: list[AuditResult] = self.repository.list_all()
        violations = [violation for result in results for violation in result.violations]
        high_or_critical = sum(
            violation.severity in {ViolationSeverity.HIGH, ViolationSeverity.CRITICAL}
            for violation in violations
        )
        return AnalyticsSummary(
            total_calls=len(results),
            completed_calls=sum(result.status.value == "completed" for result in results),
            failed_calls=sum(result.status.value == "failed" for result in results),
            total_violations=len(violations),
            high_or_critical_violations=high_or_critical,
            average_risk_score=round(sum(result.risk_score for result in results) / len(results), 2) if results else 0,
        )
