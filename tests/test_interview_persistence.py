from unittest.mock import Mock

from backend.core.exceptions import ProviderError
from frontend.pages import interview, results, setup


def _interview_state(account=True):
    state = {
        "interview_id": "interview-123",
        "name": "Candidate",
        "role": "Engineer",
        "questions": ["Explain your approach."],
        "interview_transcript": "",
        "conversation_records": [],
        "current_main_index": 0,
        "current_follow_up_count": 0,
    }
    if account:
        state["auth_user"] = {"user_id": "user-456"}
    return state


def test_failed_answer_save_is_visible_retryable_and_idempotent(monkeypatch):
    state = _interview_state()
    monkeypatch.setattr(interview.st, "session_state", state)
    update = Mock(
        side_effect=[
            ProviderError(
                "qdrant",
                "connection",
                "Interview storage is unavailable.",
                retryable=True,
            ),
            {"interview_id": "interview-123"},
        ]
    )
    monkeypatch.setattr(interview, "update_interview_state", update)

    saved = interview._save_text_answer(
        "main", "Explain your approach.", "I would start by clarifying the requirements.", "main-1"
    )

    assert saved is False
    assert state["answer_persistence_error"] == "Interview storage is unavailable."
    assert state["answer_persistence_status"] == "save_failed"
    assert state["answer_persistence_retryable"] is True
    assert state["answer_persistence_statuses"][
        "interview-123:main-1:attempt-1"
    ] == "save_failed"
    assert len(state["conversation_records"]) == 1
    assert "clarifying the requirements" in state["interview_transcript"]
    assert state["conversation_records"][0]["interview_id"] == "interview-123"
    assert state["conversation_records"][0]["question_id"] == "main-1"
    assert state["conversation_records"][0]["attempt"] == 1
    assert state["conversation_records"][0]["persistence_attempt"] == 1

    saved = interview._save_text_answer(
        "main", "Explain your approach.", "I would start by clarifying the requirements.", "main-1"
    )

    assert saved is True
    assert len(state["conversation_records"]) == 1
    assert (
        state["conversation_records"][0]["record_id"]
        == "interview-123:main-1:attempt-1"
    )
    assert state["conversation_records"][0]["persistence_attempt"] == 2
    assert state["answer_persistence_status"] == "saved"
    assert state["answer_persistence_statuses"][
        "interview-123:main-1:attempt-1"
    ] == "saved"
    assert "answer_persistence_error" not in state
    assert update.call_count == 2
    assert update.call_args_list[0].args[0] == update.call_args_list[1].args[0]


def test_successful_answer_save_confirms_before_marking_saved_and_deduplicates(monkeypatch):
    state = _interview_state()
    monkeypatch.setattr(interview.st, "session_state", state)

    def confirm_answer_save(interview_id, **_kwargs):
        assert _kwargs["user_id"] == "user-456"
        assert state["answer_persistence_status"] == "pending"
        assert state["answer_persistence_statuses"][
            "interview-123:main-1:attempt-1"
        ] == "pending"
        return {"interview_id": interview_id}

    update = Mock(side_effect=confirm_answer_save)
    monkeypatch.setattr(interview, "update_interview_state", update)

    answer = "I would clarify the requirements."
    assert interview._save_text_answer(
        "main", "Explain your approach.", answer, "main-1"
    )
    assert state["answer_persistence_status"] == "saved"
    assert len(state["conversation_records"]) == 1
    assert update.call_count == 1

    assert interview._save_text_answer(
        "main", "Explain your approach.", answer, "main-1"
    )

    assert len(state["conversation_records"]) == 1
    assert update.call_count == 1


def test_answer_is_not_marked_saved_without_qdrant_confirmation(monkeypatch):
    state = _interview_state()
    monkeypatch.setattr(interview.st, "session_state", state)
    monkeypatch.setattr(interview, "update_interview_state", Mock(return_value=None))

    assert not interview._save_text_answer(
        "main", "Explain your approach.", "I would clarify the requirements.", "main-1"
    )

    assert state["answer_persistence_status"] == "save_failed"
    assert state["answer_persistence_statuses"][
        "interview-123:main-1:attempt-1"
    ] == "save_failed"


def test_guest_answers_stay_in_session_without_qdrant_writes(monkeypatch):
    state = _interview_state(account=False)
    monkeypatch.setattr(interview.st, "session_state", state)
    update = Mock()
    monkeypatch.setattr(interview, "update_interview_state", update)

    assert interview._save_text_answer(
        "main", "Explain your approach.", "I would clarify the requirements.", "main-1"
    )

    update.assert_not_called()
    assert len(state["conversation_records"]) == 1
    assert state["answer_persistence_status"] == "session_only"


def test_guest_active_interview_state_is_not_persisted(monkeypatch):
    monkeypatch.setattr(setup.st, "session_state", {})
    update = Mock()
    monkeypatch.setattr(setup, "update_interview_state", update)

    setup._save_active_interview_state("text")

    update.assert_not_called()


def test_active_status_is_preserved_when_active_state_save_fails(monkeypatch):
    state = _interview_state()
    state["interview_status"] = "active"
    monkeypatch.setattr(setup.st, "session_state", state)
    monkeypatch.setattr(
        setup,
        "update_interview_state",
        Mock(
            side_effect=ProviderError(
                "qdrant", "connection", "Interview storage is unavailable."
            )
        ),
    )
    monkeypatch.setattr(setup.st, "warning", Mock())

    setup._save_active_interview_state("text")

    assert state["interview_status"] == "active"


def test_scorecard_save_failure_is_retryable_with_same_interview_id(monkeypatch):
    state = {
        "auth_user": {"user_id": "user-456"},
        "interview_id": "interview-123",
        "name": "Candidate",
        "role": "Engineer",
        "mode": "text",
        "interview_status": "completed",
        "result": {"interview_score": 80},
        "interview_transcript": "Candidate answer",
        "conversation_records": [],
        "answer_persistence_error": "Previous answer save failed.",
    }
    monkeypatch.setattr(results.st, "session_state", state)
    save = Mock(
        side_effect=[
            ProviderError(
                "qdrant",
                "connection",
                "Interview storage is unavailable.",
                retryable=True,
            ),
            None,
        ]
    )
    monkeypatch.setattr(results, "save_interview", save)

    assert results._save_current_interview() == "Interview storage is unavailable."
    assert "saved_interview_id" not in state
    assert state["scorecard_persistence_status"] == "save_failed"
    assert state["scorecard_persistence_retryable"] is True
    assert state["interview_status"] == "completed"
    assert state["result"]["interview_score"] == 80

    assert results._save_current_interview() is None

    assert state["saved_interview_id"] == "interview-123"
    assert state["scorecard_persistence_status"] == "saved"
    assert "answer_persistence_error" not in state
    assert save.call_count == 2
    assert save.call_args_list[0].args[1] == save.call_args_list[1].args[1]

    assert results._save_current_interview() is None
    assert save.call_count == 2


def test_successful_scorecard_save_is_confirmed_and_idempotent(monkeypatch):
    state = {
        "auth_user": {"user_id": "user-456"},
        "interview_id": "interview-123",
        "name": "Candidate",
        "role": "Engineer",
        "mode": "text",
        "interview_status": "completed",
        "result": {"interview_score": 80},
        "interview_transcript": "Candidate answer",
        "conversation_records": [],
    }
    monkeypatch.setattr(results.st, "session_state", state)

    def confirm_scorecard_save(*args, **kwargs):
        assert args[1] == "interview-123"
        assert not kwargs
        assert state["scorecard_persistence_status"] == "pending"

    save = Mock(side_effect=confirm_scorecard_save)
    monkeypatch.setattr(results, "save_interview", save)

    assert results._save_current_interview() is None
    assert state["scorecard_persistence_status"] == "saved"
    assert state["saved_interview_id"] == "interview-123"
    assert state["interview_status"] == "completed"

    assert results._save_current_interview() is None
    assert save.call_count == 1
