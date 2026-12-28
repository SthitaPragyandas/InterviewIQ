import logging


# This configures concise application logging without replacing host handlers.
def configure_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


# This logs provider failure metadata without response bodies or user content.
def log_provider_failure(
    provider, category, error, status_code=None, operation="request"
):
    logging.getLogger("interviewiq.providers").warning(
        "provider_failure provider=%s category=%s operation=%s status_code=%s exception_type=%s",
        provider,
        category,
        operation,
        status_code,
        type(error).__name__,
    )
