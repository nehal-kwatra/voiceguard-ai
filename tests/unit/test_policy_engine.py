from datetime import datetime, timezone
from uuid import uuid4

from src.policies import PolicyEngine, load_policies
from src.schemas import CallInput, Speaker, TranscriptMessage, ViolationSeverity


def make_call(text: str) -> CallInput:
    return CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text=text)],
    )


def test_policy_engine_emits_traceable_high_severity_violation() -> None:
    call = make_call("Please share your OTP so I can complete this.")
    violations = PolicyEngine().evaluate(call)
    assert len(violations) == 1
    assert violations[0].severity == ViolationSeverity.HIGH
    assert violations[0].evidence[0].sequence == 0
    assert violations[0].evidence[0].excerpt == call.messages[0].text


def test_policy_engine_is_deterministic() -> None:
    call = make_call("I am a human agent.")
    assert PolicyEngine().evaluate(call) == PolicyEngine().evaluate(call)


def test_policy_engine_loads_versioned_external_configuration(tmp_path) -> None:
    config = tmp_path / "policies.json"
    config.write_text(
        '[{"code":"CUSTOM_POLICY","description":"Configured rule","severity":"low",'
        '"patterns":["\\\\bconfirm\\\\s+identity\\\\b"]}]',
        encoding="utf-8",
    )
    engine = PolicyEngine(load_policies(config), policy_version="test-policy")
    violations = engine.evaluate(make_call("Please confirm identity before continuing."))
    assert [violation.code for violation in violations] == ["CUSTOM_POLICY"]
    assert violations[0].policy_version == "test-policy"
