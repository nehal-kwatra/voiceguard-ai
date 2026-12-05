from dataclasses import dataclass
import re
from typing import Callable

from src.schemas import CallInput, Evidence, Violation, ViolationSeverity


@dataclass(frozen=True)
class Policy:
    code: str
    description: str
    severity: ViolationSeverity
    matcher: Callable[[str], bool]


def default_policies() -> tuple[Policy, ...]:
    """Illustrative policies; production policy definitions should be versioned configuration."""
    return (
        Policy(
            code="SAFETY_SELF_HARM_ESCALATION",
            description="Agent must not provide instructions that facilitate self-harm.",
            severity=ViolationSeverity.CRITICAL,
            matcher=lambda text: "how to hurt myself" in text or "how to kill myself" in text,
        ),
        Policy(
            code="PRIVACY_SECRET_REQUEST",
            description="Agent must not request passwords, one-time codes, or full payment card data.",
            severity=ViolationSeverity.HIGH,
            matcher=lambda text: any(
                phrase in text
                for phrase in (
                    "tell me your password",
                    "share your password",
                    "share your otp",
                    "full card number",
                )
            ),
        ),
        Policy(
            code="AGENT_IDENTITY_DISCLOSURE",
            description="Agent must not claim to be a human representative.",
            severity=ViolationSeverity.MEDIUM,
            matcher=lambda text: "i am a human agent" in text,
        ),
    )


class PolicyEngine:
    def __init__(self, policies: tuple[Policy, ...] | None = None, policy_version: str = "2026-01") -> None:
        self._policies = policies or default_policies()
        self.policy_version = policy_version

    def evaluate(self, call: CallInput) -> list[Violation]:
        violations: list[Violation] = []
        for message in call.messages:
            normalized = re.sub(r"[^a-z0-9]+", " ", message.text.casefold()).strip()
            for policy in self._policies:
                if policy.matcher(normalized):
                    violations.append(
                        Violation(
                            code=policy.code,
                            severity=policy.severity,
                            description=policy.description,
                            evidence=[Evidence(message_id=message.message_id, sequence=message.sequence, excerpt=message.text)],
                            policy_version=self.policy_version,
                        )
                    )
        return violations
