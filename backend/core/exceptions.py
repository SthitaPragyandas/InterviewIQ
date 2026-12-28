import random
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


class ProviderError(RuntimeError):
    def __init__(
        self,
        provider,
        category,
        message,
        status_code=None,
        retryable=False,
        retry_after=None,
    ):
        super().__init__(message)
        self.provider = provider
        self.category = category
        self.status_code = status_code
        self.retryable = retryable
        self.retry_after = retry_after


# This extracts a bounded Retry-After delay from a provider response.
def retry_after_seconds(headers):
    if not headers:
        return None
    value = headers.get("Retry-After")
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())


# This adds capped exponential backoff and jitter to a retryable failure.
def retry_delay(error, attempt, max_delay=5.0):
    requested_delay = error.retry_after
    if requested_delay is None:
        delay = min(0.5 * (2 ** attempt), max_delay)
    else:
        delay = min(requested_delay, max_delay)
    jitter_limit = min(0.25, max_delay - delay)
    return delay + random.uniform(0.0, jitter_limit)


# This returns a safe public message without exposing provider response details.
def public_error_message(provider, category, fallback):
    if category == "rate_limit":
        if provider == "groq":
            return "The AI service is receiving too many requests. Please wait and try again."
        return "The video interview service is receiving too many requests. Please wait and try again."
    if category == "quota_exhausted":
        if provider == "groq":
            return "The AI service has reached its current usage limit. Please try again after it resets."
        return "The video interview service has reached its current usage limit. Please try again later."
    return fallback
