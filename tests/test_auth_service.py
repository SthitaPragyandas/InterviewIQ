from unittest.mock import Mock

import pytest

from backend.core.exceptions import ProviderError
from backend.services import auth_service
from backend.services.auth_service import _hash_password, _normalize_email, _password_matches
from backend.services.ai_service import make_follow_up


def test_password_hash_is_salted_and_verifies_only_the_original_password():
    first_hash = _hash_password("test-password-123")
    second_hash = _hash_password("test-password-123")

    assert first_hash != second_hash
    assert _password_matches("test-password-123", first_hash)
    assert not _password_matches("wrong-password", first_hash)


def test_email_is_normalized_and_rejects_invalid_addresses():
    assert _normalize_email("  Person@Example.com ") == "person@example.com"
    with pytest.raises(ValueError, match="valid email"):
        _normalize_email("not-an-email")


def test_password_length_is_validated():
    with pytest.raises(ValueError, match="8 and 128"):
        _hash_password("short")


def test_follow_up_limit_stops_before_calling_groq(monkeypatch):
    monkeypatch.setenv("MAX_FOLLOW_UPS_PER_QUESTION", "2")
    assert make_follow_up(
        "Software Developer",
        "Python experience",
        "How does FastAPI handle async requests?",
        "Candidate: It uses async functions.",
        2,
    ) is None


def test_active_interview_termination_persists_terminated_status(monkeypatch):
    monkeypatch.setattr(
        auth_service,
        "get_interview_state",
        Mock(
            return_value={
                "interview_status": "active",
                "name": "Candidate",
                "role": "Engineer",
                "mode": "text",
                "questions": ["Question"],
                "transcript": "Answer",
            }
        ),
    )
    update_operation = Mock(
        return_value={"interview_status": "terminated"}
    )
    monkeypatch.setattr(auth_service, "update_interview_state", update_operation)

    terminated = auth_service.terminate_interview(
        "interview-123", user_id="user-456"
    )

    assert terminated["interview_status"] == "terminated"
    assert update_operation.call_args.kwargs["status"] == "terminated"
    assert update_operation.call_args.args[0] == "interview-123"


def test_already_terminated_interview_is_not_updated_again(monkeypatch):
    payload = {"interview_status": "terminated"}
    monkeypatch.setattr(
        auth_service,
        "get_interview_state",
        Mock(return_value=payload),
    )
    update_operation = Mock()
    monkeypatch.setattr(auth_service, "update_interview_state", update_operation)

    assert (
        auth_service.terminate_interview("interview-123", user_id="user-456")
        is payload
    )

    update_operation.assert_not_called()


def test_termination_write_failure_propagates_without_success_result(monkeypatch):
    monkeypatch.setattr(
        auth_service,
        "get_interview_state",
        Mock(
            return_value={
                "interview_status": "active",
                "name": "Candidate",
                "role": "Engineer",
                "mode": "text",
                "questions": [],
                "transcript": "",
            }
        ),
    )
    update_operation = Mock(
        side_effect=ProviderError(
            "qdrant", "connection", "Interview storage is unavailable."
        )
    )
    monkeypatch.setattr(auth_service, "update_interview_state", update_operation)

    with pytest.raises(ProviderError, match="Interview storage is unavailable"):
        auth_service.terminate_interview("interview-123", user_id="user-456")
