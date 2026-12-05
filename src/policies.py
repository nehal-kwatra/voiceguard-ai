from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
from typing import Callable

from src.schemas import CallInput, Evidence, Violation, ViolationSeverity


@dataclass(frozen=True)
class Policy:
    code: str
    description: str
    severity: ViolationSeverity
    matcher: Callable[[str], bool]


def _compile_patterns(patterns: list[str]) -> Callable[[str], bool]:
    """Compile configured patterns once; evaluation remains deterministic and local."""
    if not patterns:
        raise ValueError("policy must define at least one pattern")
    compiled = tuple(re.compile(pattern) for pattern in patterns)
    return lambda text: any(pattern.search(text) is not None for pattern in compiled)


def load_policies(path: str | Path | None = None) -> tuple[Policy, ...]:
    """Load version-controlled policy definitions without embedding transcript fixtures."""
    policy_path = Path(path or os.getenv("VOICEGUARD_POLICY_FILE", "policies/default.json"))
    with policy_path.open(encoding="utf-8") as policy_file:
        definitions = json.load(policy_file)
    if not isinstance(definitions, list) or not definitions:
        raise ValueError("policy configuration must be a non-empty JSON array")

    policies: list[Policy] = []
    for definition in definitions:
        if not isinstance(definition, dict):
            raise ValueError("each policy definition must be an object")
        policies.append(
            Policy(
                code=str(definition["code"]),
                description=str(definition["description"]),
                severity=ViolationSeverity(definition["severity"]),
                matcher=_compile_patterns(list(definition["patterns"])),
            )
        )
    return tuple(policies)


def default_policies() -> tuple[Policy, ...]:
    return load_policies()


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
