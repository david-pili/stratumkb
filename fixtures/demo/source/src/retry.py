"""Retry scheduling for the synthetic queue project."""


def retry_delay(attempt):
    """Return the delay in seconds for a zero-based attempt number."""
    return min(2 ** min(attempt, 5), 30)
