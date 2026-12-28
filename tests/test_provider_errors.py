import json
from contextlib import nullcontext
from unittest.mock import Mock

import httpx
import pytest
import requests
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from backend.core.exceptions import ProviderError, retry_after_seconds, retry_delay
from backend.core.logging_config import log_provider_failure
from backend.services import ai_service, auth_service, avatar_service
from frontend.pages import setup
from utils.helpers import ERROR_MESSAGES


class FakeStatusError(Exception):
    def __init__(self, status_code, body=None, headers=None):
        self.status_code = status_code
        self.body = body or {}
        self.response = httpx.Response(status_code, headers=headers or {})


def _beyond_response(status_code, body=None, headers=None):
    response = requests.Response()
    response.status_code = status_code
    response.headers.update(headers or {})
    response._content = json.dumps(body or {}).encode("utf-8")
    return response


def test_retry_after_is_parsed_and_backoff_is_capped(monkeypatch):
    monkeypatch.setattr("backend.core.exceptions.random.uniform", Mock(return_value=0))
    error = ProviderError(
        "groq",
        "rate_limit",
        "safe message",
        retryable=True,
        retry_after=20,
    )

    assert retry_after_seconds({"Retry-After": "2.5"}) == 2.5
    assert retry_delay(error, attempt=0) == 5.0


def test_groq_quota_is_not_treated_as_a_retryable_rate_limit():
    error = FakeStatusError(
        429,
        {"error": {"code": "insufficient_quota"}},
        {"Retry-After": "3"},
    )

    classified = ai_service._classify_groq_error(error, ERROR_MESSAGES["E7"])

    assert classified.provider == "groq"
    assert classified.category == "quota_exhausted"
    assert not classified.retryable
    assert classified.retry_after == 3
    assert "usage limit" in str(classified)


def test_groq_rate_limit_preserves_retry_after():
    error = FakeStatusError(
        429,
        {"error": {"code": "rate_limit_exceeded"}},
        {"Retry-After": "2"},
    )

    classified = ai_service._classify_groq_error(error, ERROR_MESSAGES["E7"])

    assert classified.category == "rate_limit"
    assert classified.retryable
    assert classified.retry_after == 2


def test_groq_authentication_failure_does_not_retry(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    request = Mock(side_effect=FakeStatusError(401))
    monkeypatch.setattr(ai_service, "request_json", request)

    with pytest.raises(ProviderError) as raised:
        ai_service.make_questions("Engineer", "Resume")

    assert raised.value.category == "authentication"
    assert str(raised.value) == ERROR_MESSAGES["E7"]
    assert request.call_count == 1


def test_groq_transient_failure_retries_once(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    delays = []
    request = Mock(
        side_effect=[
            FakeStatusError(503),
            {
            "questions": [
                "Explain your approach.",
                "Describe one project.",
                "How did you solve a challenge?",
            ]
            },
        ]
    )

    monkeypatch.setattr(ai_service, "request_json", request)
    monkeypatch.setattr(ai_service.time, "sleep", delays.append)

    questions = ai_service.make_questions("Engineer", "Resume")

    assert len(questions) == 3
    assert request.call_count == 2
    assert len(delays) == 1
    assert 0.5 <= delays[0] <= 0.75


@pytest.mark.parametrize(
    ("error", "category"),
    [
        (httpx.ConnectError("private host"), "network"),
        (httpx.ReadTimeout("private timeout"), "timeout"),
    ],
)
def test_groq_network_and_timeout_errors_are_retryable(error, category):
    classified = ai_service._classify_groq_error(error, ERROR_MESSAGES["E7"])

    assert classified.provider == "groq"
    assert classified.category == category
    assert classified.retryable
    assert str(classified) == ERROR_MESSAGES["E7"]


def test_groq_invalid_request_keeps_e7_and_does_not_retry(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    request = Mock(side_effect=FakeStatusError(400))
    monkeypatch.setattr(ai_service, "request_json", request)

    with pytest.raises(ProviderError) as raised:
        ai_service.make_questions("Engineer", "Resume")

    assert raised.value.category == "invalid_request"
    assert str(raised.value) == ERROR_MESSAGES["E7"]
    request.assert_called_once()


def test_groq_quota_error_does_not_retry(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    request = Mock(
        side_effect=FakeStatusError(
            429,
            {"error": {"code": "insufficient_quota"}},
        )
    )
    monkeypatch.setattr(ai_service, "request_json", request)

    with pytest.raises(ProviderError) as raised:
        ai_service.make_questions("Engineer", "Resume")

    assert raised.value.category == "quota_exhausted"
    request.assert_called_once()


def test_groq_scoring_failure_keeps_e8_user_message(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    request = Mock(side_effect=FakeStatusError(400))
    monkeypatch.setattr(ai_service, "request_json", request)

    with pytest.raises(ProviderError) as raised:
        ai_service.score_interview("Engineer", "Resume", ["Question"], "Answer")

    assert raised.value.category == "invalid_request"
    assert str(raised.value) == ERROR_MESSAGES["E8"]
    request.assert_called_once()


def test_beyond_presence_429_distinguishes_rate_limit_and_quota():
    rate_limit = avatar_service._classify_beyond_response(
        _beyond_response(429, {"error": {"code": "rate_limited"}}),
        "E10",
        "GET",
    )
    quota = avatar_service._classify_beyond_response(
        _beyond_response(429, {"error": {"code": "quota_exceeded"}}),
        "E10",
        "POST",
    )

    assert rate_limit.category == "rate_limit"
    assert rate_limit.retryable
    assert quota.category == "quota_exhausted"
    assert not quota.retryable
    assert str(quota) == ERROR_MESSAGES["E9"]


def test_beyond_presence_does_not_retry_non_idempotent_creation():
    response = _beyond_response(503)

    get_error = avatar_service._classify_beyond_response(response, "E12", "GET")
    post_error = avatar_service._classify_beyond_response(response, "E10", "POST")

    assert get_error.category == "transient"
    assert get_error.retryable
    assert post_error.category == "transient"
    assert not post_error.retryable


def test_beyond_presence_missing_key_does_not_call_provider(monkeypatch):
    missing_key = ProviderError(
        "beyond_presence",
        "missing_credentials",
        ERROR_MESSAGES["E6"].format(KEY_NAME="BEY_API_KEY"),
    )
    request = Mock()
    monkeypatch.setattr(avatar_service, "get_key", Mock(side_effect=missing_key))
    monkeypatch.setattr(avatar_service.requests, "request", request)

    with pytest.raises(ProviderError) as raised:
        avatar_service.provider_request("GET", "/v1/usage", "E10")

    assert raised.value.category == "missing_credentials"
    assert "add BEY_API_KEY" in str(raised.value)
    request.assert_not_called()


def test_beyond_presence_authentication_failure_is_safe(monkeypatch, caplog):
    monkeypatch.setattr(avatar_service, "get_key", lambda _: "private-beyond-key")
    request = Mock(return_value=_beyond_response(401))
    monkeypatch.setattr(avatar_service.requests, "request", request)

    with pytest.raises(ProviderError) as raised:
        avatar_service.provider_request("GET", "/v1/usage", "E10")

    assert raised.value.category == "authentication"
    assert str(raised.value) == ERROR_MESSAGES["E11"]
    assert "private-beyond-key" not in caplog.text


@pytest.mark.parametrize(
    ("transport_error", "category"),
    [
        (requests.ConnectionError("private network detail"), "network"),
        (requests.Timeout("private timeout detail"), "timeout"),
    ],
)
def test_beyond_presence_transport_errors_are_classified_safely(
    monkeypatch, caplog, transport_error, category
):
    monkeypatch.setattr(avatar_service, "get_key", lambda _: "private-beyond-key")
    request = Mock(side_effect=transport_error)
    monkeypatch.setattr(avatar_service.requests, "request", request)

    with pytest.raises(ProviderError) as raised:
        avatar_service.provider_request("GET", "/v1/usage", "E10")

    assert raised.value.category == category
    assert raised.value.retryable
    assert str(raised.value) == ERROR_MESSAGES["E10"]
    assert "private network detail" not in caplog.text
    assert "private timeout detail" not in caplog.text


def test_beyond_presence_invalid_json_is_reported_as_safe_provider_error(monkeypatch):
    monkeypatch.setattr(avatar_service, "get_key", lambda _: "test-key")
    response = requests.Response()
    response.status_code = 200
    response._content = b"not-json"
    monkeypatch.setattr(
        avatar_service.requests, "request", Mock(return_value=response)
    )

    with pytest.raises(ProviderError) as raised:
        avatar_service.provider_request("GET", "/v1/usage", "E10")

    assert raised.value.category == "invalid_response"
    assert str(raised.value) == ERROR_MESSAGES["E10"]


def test_beyond_presence_missing_agent_id_is_invalid_response(monkeypatch):
    monkeypatch.setattr(avatar_service, "provider_request", Mock(return_value={}))

    with pytest.raises(ProviderError) as raised:
        avatar_service.create_interviewer(
            "Candidate", "Engineer", ["Question 1", "Question 2", "Question 3"]
        )

    assert raised.value.category == "invalid_response"
    assert str(raised.value) == ERROR_MESSAGES["E10"]


def test_video_setup_reports_provider_errors_without_crashing(monkeypatch):
    monkeypatch.setattr(
        setup.st,
        "session_state",
        {
            "name": "Candidate",
            "role": "Engineer",
            "questions": ["Question 1", "Question 2", "Question 3"],
        },
    )
    monkeypatch.setattr(setup.st, "spinner", lambda _: nullcontext())
    monkeypatch.setattr(setup.st, "error", Mock())
    monkeypatch.setattr(
        setup,
        "create_interviewer",
        Mock(
            side_effect=ProviderError(
                "beyond_presence", "network", ERROR_MESSAGES["E10"]
            )
        ),
    )

    assert setup._start_video_interview() is False
    setup.st.error.assert_called_once_with(ERROR_MESSAGES["E10"])


def test_qdrant_connection_error_is_classified_separately_and_safely(caplog):
    error = ResponseHandlingException(httpx.ConnectError("private connection detail"))

    with pytest.raises(ProviderError) as raised:
        auth_service._store_operation(
            lambda: (_ for _ in ()).throw(error),
            operation_name="read_interview",
        )

    assert raised.value.provider == "qdrant"
    assert raised.value.category == "connection"
    assert "private connection detail" not in caplog.text
    assert "provider=qdrant" in caplog.text
    assert "operation=read_interview" in caplog.text


def test_qdrant_authentication_error_is_classified_by_status():
    error = UnexpectedResponse(
        401,
        "Unauthorized",
        b"provider response body",
        httpx.Headers(),
    )

    category, status_code, retryable, _ = auth_service._classify_qdrant_error(error)

    assert (category, status_code, retryable) == ("authentication", 401, False)


def test_qdrant_timeout_is_retryable():
    category, status_code, retryable, _ = auth_service._classify_qdrant_error(
        httpx.ReadTimeout("private timeout detail")
    )

    assert category == "timeout"
    assert status_code is None
    assert retryable


def test_provider_logs_do_not_include_exception_messages(caplog):
    sensitive_error = RuntimeError("private resume and answer contents")

    log_provider_failure(
        "groq",
        "transient",
        sensitive_error,
        status_code=503,
        operation="score_interview",
    )

    assert "private resume and answer contents" not in caplog.text
    assert "provider=groq" in caplog.text
    assert "category=transient" in caplog.text
    assert "status_code=503" in caplog.text
