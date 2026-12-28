from unittest.mock import Mock

import pytest

from backend.core import config
from backend.core.exceptions import ProviderError
from backend.services import auth_service
from utils.helpers import get_key


def test_environment_secret_takes_precedence_over_streamlit_secret(monkeypatch):
    monkeypatch.setattr(config.st, "secrets", {"GROQ_API_KEY": "cloud-key"})
    monkeypatch.setenv("GROQ_API_KEY", "environment-key")

    assert config.get_secret("GROQ_API_KEY") == "environment-key"


def test_provider_secret_falls_back_to_streamlit_secrets(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(config.st, "secrets", {"GROQ_API_KEY": "cloud-key"})

    assert config.get_secret("GROQ_API_KEY") == "cloud-key"


@pytest.mark.parametrize(
    "requested_name",
    ["BEY_API_KEY", "BEYOND_PRESENCE_API_KEY"],
)
def test_beyond_presence_secret_accepts_legacy_environment_name(
    monkeypatch, requested_name
):
    monkeypatch.delenv("BEYOND_PRESENCE_API_KEY", raising=False)
    monkeypatch.setenv("BEY_API_KEY", "legacy-key")
    monkeypatch.setattr(config.st, "secrets", {})

    assert config.get_secret(requested_name) == "legacy-key"


def test_setting_uses_streamlit_secrets(monkeypatch):
    monkeypatch.delenv("QDRANT_URL", raising=False)
    monkeypatch.setattr(config.st, "secrets", {"QDRANT_URL": "https://cloud.example"})

    assert config.get_setting("QDRANT_URL") == "https://cloud.example"


def test_setting_preserves_explicit_empty_environment_values(monkeypatch):
    monkeypatch.setenv("QDRANT_URL", "")
    monkeypatch.setattr(config.st, "secrets", {"QDRANT_URL": "https://cloud.example"})

    assert config.get_setting("QDRANT_URL", "http://localhost:6333") == ""


def test_missing_provider_secret_keeps_existing_e6_message(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(config.st, "secrets", {})

    with pytest.raises(Exception, match="add GROQ_API_KEY"):
        get_key("GROQ_API_KEY")


def test_loads_local_dotenv_file_without_using_the_project_env(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("INTERVIEWIQ_TEST_GROQ_KEY=local-test-key\n")
    monkeypatch.setenv("INTERVIEWIQ_TEST_GROQ_KEY", "")
    monkeypatch.setattr(config.st, "secrets", {})

    config.load_dotenv(env_file, override=True)

    assert config.get_secret("INTERVIEWIQ_TEST_GROQ_KEY") == "local-test-key"


@pytest.mark.parametrize(
    ("requested_name", "secret_values", "expected"),
    [
        (
            "BEY_API_KEY",
            {"BEYOND_PRESENCE_API_KEY": "canonical-secret"},
            "canonical-secret",
        ),
        (
            "BEYOND_PRESENCE_API_KEY",
            {"BEY_API_KEY": "legacy-secret"},
            "legacy-secret",
        ),
    ],
)
def test_beyond_presence_aliases_work_with_streamlit_secrets(
    monkeypatch, requested_name, secret_values, expected
):
    monkeypatch.delenv("BEY_API_KEY", raising=False)
    monkeypatch.delenv("BEYOND_PRESENCE_API_KEY", raising=False)
    monkeypatch.setattr(config.st, "secrets", secret_values)

    assert config.get_secret(requested_name) == expected


def test_missing_secret_has_typed_safe_error(monkeypatch, caplog):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(config.st, "secrets", {})

    with pytest.raises(ProviderError) as raised:
        get_key("GROQ_API_KEY")

    assert raised.value.provider == "groq"
    assert raised.value.category == "missing_credentials"
    assert "private-key-value" not in caplog.text


def test_qdrant_cloud_client_uses_configured_url_and_api_key_without_logging(
    monkeypatch, caplog
):
    client = object()
    monkeypatch.setattr(auth_service, "_client", None)
    qdrant_factory = Mock(return_value=client)
    monkeypatch.setattr(auth_service, "QdrantClient", qdrant_factory)
    monkeypatch.setattr(
        auth_service,
        "get_setting",
        lambda name, default=None: "https://qdrant.example" if name == "QDRANT_URL" else default,
    )
    monkeypatch.setattr(
        auth_service,
        "get_secret",
        lambda name: "private-qdrant-key" if name == "QDRANT_API_KEY" else None,
    )

    assert auth_service._create_client() is client

    qdrant_factory.assert_called_once_with(
        url="https://qdrant.example",
        api_key="private-qdrant-key",
        timeout=5,
    )
    assert "private-qdrant-key" not in caplog.text


def test_local_qdrant_client_uses_default_url_without_api_key(monkeypatch):
    qdrant_factory = Mock(return_value=object())
    monkeypatch.setattr(auth_service, "_client", None)
    monkeypatch.setattr(auth_service, "QdrantClient", qdrant_factory)
    monkeypatch.setattr(auth_service, "get_setting", lambda _, default=None: default)
    monkeypatch.setattr(auth_service, "get_secret", Mock(return_value=None))

    auth_service._create_client()

    qdrant_factory.assert_called_once_with(
        url="http://localhost:6333",
        api_key=None,
        timeout=5,
    )
