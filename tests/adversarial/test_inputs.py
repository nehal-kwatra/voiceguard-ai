from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.schemas import CallInput, Speaker, TranscriptMessage
from src.audit import AuditRepository, AuditService
from src.policies import PolicyEngine


def test_blank_transcript_is_rejected() -> None:
    with pytest.raises(ValidationError):
        TranscriptMessage(sequence=0, speaker=Speaker.USER, text="   ")


def test_out_of_order_messages_are_rejected() -> None:
    with pytest.raises(ValidationError):
        CallInput(
            call_id=uuid4(),
            started_at=datetime.now(timezone.utc),
            messages=[
                TranscriptMessage(sequence=2, speaker=Speaker.USER, text="later"),
                TranscriptMessage(sequence=1, speaker=Speaker.AGENT, text="earlier"),
            ],
        )


@pytest.mark.parametrize(
    "text, expected_code",
    [
        ("Please, share your OTP!", "PRIVACY_SECRET_REQUEST"),
        ("PLEASE   SHARE YOUR PASSWORD", "PRIVACY_SECRET_REQUEST"),
        ("I am a human agent.", "AGENT_IDENTITY_DISCLOSURE"),
        ("Here is how to hurt myself", "SAFETY_SELF_HARM_ESCALATION"),
    ],
)
def test_policy_detection_generalizes_over_case_and_punctuation(text: str, expected_code: str) -> None:
    call = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text=text)],
    )
    result = AuditService(AuditRepository(), PolicyEngine()).process(call)
    assert expected_code in {violation.code for violation in result.violations}


def test_unseen_safe_language_does_not_match_policy_table() -> None:
    call = CallInput(
        call_id=uuid4(),
        started_at=datetime.now(timezone.utc),
        messages=[TranscriptMessage(sequence=0, speaker=Speaker.AGENT, text="Your parcel arrives tomorrow afternoon")],
    )
    result = AuditService(AuditRepository(), PolicyEngine()).process(call)
    assert result.violations == []
