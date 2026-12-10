"""Retries for the Gemini API. A busy model answers 503 or 429 for a moment; one retry after a
second or two usually succeeds, so a citizen sees a reply instead of "try again later"."""

from google.genai import types

RETRY_STATUSES = [429, 500, 503, 504]


def retry_options() -> types.HttpRetryOptions:
    return types.HttpRetryOptions(
        attempts=3, initial_delay=1.0, max_delay=8.0, http_status_codes=RETRY_STATUSES
    )


def http_options() -> types.HttpOptions:
    return types.HttpOptions(retry_options=retry_options())
