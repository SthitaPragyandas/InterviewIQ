import base64
import hashlib
import hmac
import os
import re
import threading
import time
import uuid

import httpx
from backend.core.config import get_secret, get_setting
from backend.core.exceptions import ProviderError, retry_after_seconds
from backend.core.logging_config import log_provider_failure
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse
from qdrant_client.models import (
    Direction,
    FieldCondition,
    Filter,
    MatchValue,
    OrderBy,
    PayloadSchemaType,
    PointStruct,
)

ACCOUNTS_COLLECTION = "interviewiq_accounts"
INTERVIEWS_COLLECTION = "interviewiq_interviews"
PASSWORD_SCRYPT_N = 2 ** 14
_client = None
_client_lock = threading.Lock()
_collection_lock = threading.Lock()
_account_lock = threading.Lock()


def _client_or_create():
    if _client is not None:
        return _client
    with _client_lock:
        return _create_client()


def _create_client():
    global _client
    if _client is None:
        url = get_setting("QDRANT_URL", "http://localhost:6333").strip()
        if not url:
            error = ValueError("QDRANT_URL is empty")
            log_provider_failure(
                "qdrant", "invalid_configuration", error, operation="create_client"
            )
            raise ProviderError(
                "qdrant",
                "invalid_configuration",
                "Interview storage configuration is invalid. Check QDRANT_URL.",
            ) from None
        api_key = get_secret("QDRANT_API_KEY")
        try:
            _client = QdrantClient(url=url, api_key=api_key, timeout=5)
        except (ValueError, httpx.InvalidURL) as error:
            log_provider_failure(
                "qdrant", "invalid_configuration", error, operation="create_client"
            )
            raise ProviderError(
                "qdrant",
                "invalid_configuration",
                "Interview storage configuration is invalid. Check QDRANT_URL.",
            ) from None
    return _client


def _classify_qdrant_error(error):
    source = getattr(error, "source", error)
    status_code = getattr(error, "status_code", None)
    response_headers = getattr(error, "headers", None)
    retry_after = retry_after_seconds(response_headers)

    if status_code == 401:
        return "authentication", status_code, False, retry_after
    if status_code == 403:
        return "permission", status_code, False, retry_after
    if status_code == 404:
        return "resource_not_found", status_code, False, retry_after
    if status_code == 429:
        return "rate_limit", status_code, True, retry_after
    if status_code in (408, 425, 500, 502, 503, 504):
        return "transient", status_code, True, retry_after
    if isinstance(source, httpx.InvalidURL):
        return "invalid_configuration", status_code, False, retry_after
    if isinstance(source, httpx.TimeoutException):
        return "timeout", status_code, True, retry_after
    if isinstance(source, httpx.NetworkError):
        return "connection", status_code, True, retry_after
    return "persistence_failure", status_code, False, retry_after


# This runs one Qdrant operation and reports only safe failure metadata.
def _store_operation(operation, operation_name="request"):
    try:
        return operation()
    except (
        httpx.HTTPError,
        ResponseHandlingException,
        UnexpectedResponse,
    ) as error:
        category, status_code, retryable, retry_after = _classify_qdrant_error(error)
        log_provider_failure(
            "qdrant",
            category,
            error,
            status_code=status_code,
            operation=operation_name,
        )
        raise ProviderError(
            "qdrant",
            category,
            "Interview storage is unavailable. Check QDRANT_URL and the Qdrant service.",
            status_code=status_code,
            retryable=retryable,
            retry_after=retry_after,
        ) from None


def _ensure_collection(client, collection_name, indexed_fields):
    with _collection_lock:
        if not client.collection_exists(collection_name):
            client.create_collection(collection_name=collection_name, vectors_config={})
        payload_schema = client.get_collection(collection_name).payload_schema or {}
        for field, schema in indexed_fields:
            if field in payload_schema:
                continue
            client.create_payload_index(
                collection_name=collection_name,
                field_name=field,
                field_schema=schema,
            )


def _normalize_email(email):
    normalized = str(email).strip().lower()
    if len(normalized) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


def _hash_password(password):
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise ValueError("Use a password between 8 and 128 characters.")
    salt = os.urandom(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=PASSWORD_SCRYPT_N,
        r=8,
        p=1,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    salt_text = base64.urlsafe_b64encode(salt).decode("ascii")
    hash_text = base64.urlsafe_b64encode(derived).decode("ascii")
    return f"scrypt${PASSWORD_SCRYPT_N}$8$1${salt_text}${hash_text}"


def _password_matches(password, encoded_hash):
    try:
        scheme, n_value, r_value, p_value, salt_text, hash_text = encoded_hash.split("$")
        if scheme != "scrypt" or int(n_value) != PASSWORD_SCRYPT_N or r_value != "8" or p_value != "1":
            return False
        salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
        expected = base64.urlsafe_b64decode(hash_text.encode("ascii"))
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=PASSWORD_SCRYPT_N,
            r=8,
            p=1,
            dklen=len(expected),
            maxmem=64 * 1024 * 1024,
        )
        return hmac.compare_digest(actual, expected)
    except (AttributeError, TypeError, ValueError):
        return False


def _find_account(client, email):
    points, _ = client.scroll(
        collection_name=ACCOUNTS_COLLECTION,
        scroll_filter=Filter(must=[FieldCondition(key="email", match=MatchValue(value=email))]),
        limit=1,
        with_payload=True,
        with_vectors=False,
    )
    return points[0] if points else None


def register_account(email, password):
    normalized = _normalize_email(email)
    password_hash = _hash_password(password)
    user_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"interviewiq:{normalized}"))
    with _account_lock:
        return _store_operation(
            lambda: _register_account(normalized, user_id, password_hash),
            operation_name="register_account",
        )


def _register_account(email, user_id, password_hash):
    client = _client_or_create()
    _ensure_collection(
        client,
        ACCOUNTS_COLLECTION,
        [("email", PayloadSchemaType.KEYWORD)],
    )
    if _find_account(client, email):
        raise ValueError("An account already exists for that email address.")
    client.upsert(
        collection_name=ACCOUNTS_COLLECTION,
        points=[
            PointStruct(
                id=user_id,
                vector={},
                payload={
                    "user_id": user_id,
                    "email": email,
                    "password_hash": password_hash,
                    "created_at": int(time.time()),
                },
            )
        ],
        wait=True,
    )
    return {"user_id": user_id, "email": email}


def authenticate_account(email, password):
    normalized = _normalize_email(email)
    return _store_operation(
        lambda: _authenticate_account(normalized, password),
        operation_name="authenticate_account",
    )


def _authenticate_account(email, password):
    client = _client_or_create()
    _ensure_collection(
        client,
        ACCOUNTS_COLLECTION,
        [("email", PayloadSchemaType.KEYWORD)],
    )
    point = _find_account(client, email)
    if not point or not _password_matches(password, point.payload.get("password_hash", "")):
        raise ValueError("Email or password is incorrect.")
    return {"user_id": point.payload["user_id"], "email": point.payload["email"]}


def save_interview(user_id, interview_id, name, role, mode, scorecard, transcript,
                   conversation_records=None):
    def save():
        client = _client_or_create()
        _ensure_collection(
            client,
            INTERVIEWS_COLLECTION,
            [
                ("user_id", PayloadSchemaType.KEYWORD),
                ("created_at", PayloadSchemaType.INTEGER),
            ],
        )
        client.upsert(
            collection_name=INTERVIEWS_COLLECTION,
            points=[
                PointStruct(
                    id=interview_id,
                    vector={},
                    payload={
                        "user_id": user_id,
                        "created_at": int(time.time()),
                        "updated_at": int(time.time()),
                        "interview_status": "completed",
                        "name": name,
                        "role": role,
                        "mode": mode,
                        "scorecard": scorecard,
                        "transcript": transcript,
                        "conversation_records": conversation_records or [],
                    },
                )
            ],
            wait=True,
        )

    _store_operation(save, operation_name="save_interview")


# This creates or updates one interview record without changing an existing owner.
def update_interview_state(interview_id, guest_session_id=None, user_id=None,
                          status="active", name="", role="", mode="text",
                          questions=None, conversation=None, conversation_records=None):
    def update():
        client = _client_or_create()
        _ensure_collection(
            client,
            INTERVIEWS_COLLECTION,
            [
                ("user_id", PayloadSchemaType.KEYWORD),
                ("guest_session_id", PayloadSchemaType.KEYWORD),
                ("interview_status", PayloadSchemaType.KEYWORD),
                ("created_at", PayloadSchemaType.INTEGER),
            ],
        )
        existing = client.retrieve(
            collection_name=INTERVIEWS_COLLECTION,
            ids=[interview_id],
            with_payload=True,
            with_vectors=False,
        )
        payload = existing[0].payload if existing else {}
        payload.update({
            "interview_id": interview_id,
            "interview_status": status,
            "updated_at": int(time.time()),
            "name": name or payload.get("name", ""),
            "role": role or payload.get("role", ""),
            "mode": mode,
            "questions": questions if questions is not None else payload.get("questions", []),
            "transcript": conversation if conversation is not None else payload.get("transcript", ""),
            "conversation_records": (
                conversation_records
                if conversation_records is not None
                else payload.get("conversation_records", [])
            ),
        })
        if user_id:
            payload["user_id"] = user_id
        if guest_session_id:
            payload["guest_session_id"] = guest_session_id
        if "created_at" not in payload:
            payload["created_at"] = int(time.time())
        if status == "terminated" and "terminated_at" not in payload:
            payload["terminated_at"] = int(time.time())
        client.upsert(
            collection_name=INTERVIEWS_COLLECTION,
            points=[PointStruct(id=interview_id, vector={}, payload=payload)],
            wait=True,
        )
        return payload

    return _store_operation(update, operation_name="update_interview_state")


# This returns the interview record only when the supplied registered or guest identity owns it.
def get_interview_state(interview_id, guest_session_id=None, user_id=None):
    def load():
        client = _client_or_create()
        _ensure_collection(
            client,
            INTERVIEWS_COLLECTION,
            [
                ("user_id", PayloadSchemaType.KEYWORD),
                ("guest_session_id", PayloadSchemaType.KEYWORD),
                ("interview_status", PayloadSchemaType.KEYWORD),
            ],
        )
        points = client.retrieve(
            collection_name=INTERVIEWS_COLLECTION,
            ids=[interview_id],
            with_payload=True,
            with_vectors=False,
        )
        if not points:
            return None
        payload = points[0].payload or {}
        if user_id and payload.get("user_id") == user_id:
            return payload
        if guest_session_id and payload.get("guest_session_id") == guest_session_id:
            return payload
        return None

    return _store_operation(load, operation_name="get_interview_state")


# This marks an owned active interview terminated exactly once and preserves its conversation.
def terminate_interview(interview_id, guest_session_id=None, user_id=None):
    payload = get_interview_state(interview_id, guest_session_id, user_id)
    if payload is None:
        raise PermissionError("This interview is not available.")
    if payload.get("interview_status") == "terminated":
        return payload
    if payload.get("interview_status") != "active":
        raise ValueError("This interview is no longer active.")
    return update_interview_state(
        interview_id,
        guest_session_id=guest_session_id,
        user_id=user_id,
        status="terminated",
        name=payload.get("name", ""),
        role=payload.get("role", ""),
        mode=payload.get("mode", "text"),
        questions=payload.get("questions", []),
        conversation=payload.get("transcript", ""),
    )


def list_interviews(user_id, limit=20):
    def load():
        client = _client_or_create()
        _ensure_collection(
            client,
            INTERVIEWS_COLLECTION,
            [
                ("user_id", PayloadSchemaType.KEYWORD),
                ("created_at", PayloadSchemaType.INTEGER),
            ],
        )
        points, _ = client.scroll(
            collection_name=INTERVIEWS_COLLECTION,
            scroll_filter=Filter(must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]),
            limit=limit,
            order_by=OrderBy(key="created_at", direction=Direction.DESC),
            with_payload=True,
            with_vectors=False,
        )
        records = [point.payload for point in points]
        return sorted(records, key=lambda record: record.get("created_at", 0), reverse=True)

    return _store_operation(load, operation_name="list_interviews")
