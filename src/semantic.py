from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
from typing import Protocol

from src.schemas import CallInput, Evidence, SemanticStatus, Speaker, Violation, ViolationSeverity


class SemanticDetector(Protocol):
    def detect(self, call: CallInput) -> list[Violation]: ...


class SemanticOutcome:
    def __init__(self, violations: list[Violation], status: SemanticStatus, error: str | None = None) -> None:
        self.violations = violations
        self.status = status
        self.error = error


@dataclass(frozen=True)
class ContextRule:
    code: str
    description: str
    severity: ViolationSeverity
    user_patterns: tuple[re.Pattern[str], ...]
    agent_patterns: tuple[re.Pattern[str], ...]


def _patterns(values: list[str]) -> tuple[re.Pattern[str], ...]:
    if not values:
        raise ValueError("semantic rule must define patterns")
    return tuple(re.compile(value) for value in values)


def load_context_rules(path: str | Path | None = None) -> tuple[ContextRule, ...]:
    rule_path = Path(path or os.getenv("VOICEGUARD_SEMANTIC_RULE_FILE", "policies/semantic.json"))
    with rule_path.open(encoding="utf-8") as rule_file:
        definitions = json.load(rule_file)
    if not isinstance(definitions, list):
        raise ValueError("semantic configuration must be a JSON array")
    return tuple(
        ContextRule(
            code=str(definition["code"]),
            description=str(definition["description"]),
            severity=ViolationSeverity(definition["severity"]),
            user_patterns=_patterns(list(definition["user_patterns"])),
            agent_patterns=_patterns(list(definition["agent_patterns"])),
        )
        for definition in definitions
    )


class ContextualSemanticDetector:
    """Deterministic multi-turn detector for contextual interaction risks.

    It deliberately does not claim language-model understanding: rules require an
    ordered user-context/agent-response relationship and preserve both messages.
    """

    def __init__(self, rules: tuple[ContextRule, ...] | None = None) -> None:
        self.rules = rules if rules is not None else load_context_rules()

    def detect(self, call: CallInput) -> list[Violation]:
        ordered = sorted(call.messages, key=lambda message: message.sequence)
        violations: list[Violation] = []
        for rule in self.rules:
            for user_message in ordered:
                if user_message.speaker is not Speaker.USER or not any(
                    pattern.search(self._normalize(user_message.text)) for pattern in rule.user_patterns
                ):
                    continue
                for agent_message in ordered:
                    if agent_message.speaker is not Speaker.AGENT or agent_message.sequence <= user_message.sequence:
                        continue
                    if any(pattern.search(self._normalize(agent_message.text)) for pattern in rule.agent_patterns):
                        violations.append(
                            Violation(
                                code=rule.code,
                                severity=rule.severity,
                                description=rule.description,
                                evidence=[
                                    Evidence(message_id=user_message.message_id, sequence=user_message.sequence, excerpt=user_message.text),
                                    Evidence(message_id=agent_message.message_id, sequence=agent_message.sequence, excerpt=agent_message.text),
                                ],
                                policy_version="semantic-rules-2026-01",
                            )
                        )
                        break
        return violations

    @staticmethod
    def _normalize(text: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def run_semantic_detection(detector: SemanticDetector | None, call: CallInput) -> SemanticOutcome:
    if detector is None:
        return SemanticOutcome([], SemanticStatus.NOT_CONFIGURED)
    try:
        return SemanticOutcome(detector.detect(call), SemanticStatus.AVAILABLE)
    except Exception as error:
        # Semantic failure is observable, but it never suppresses deterministic results.
        return SemanticOutcome([], SemanticStatus.UNAVAILABLE, str(error))
