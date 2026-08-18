from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable


_RETRY_CODES = {408, 429, 500, 502, 503, 504}


def error_code(exc: Exception) -> int | None:
    code = getattr(exc, "code", None)
    try:
        return int(code) if code is not None else None
    except (TypeError, ValueError):
        return None


def is_retryable(exc: Exception) -> bool:
    code = error_code(exc)
    if code in _RETRY_CODES:
        return True
    text = str(exc).lower()
    return any(
        x in text
        for x in [
            "429",
            "500",
            "502",
            "503",
            "504",
            "timeout",
            "temporar",
            "unavailable",
            "high demand",
            "overload",
            "connection",
        ]
    )


def is_auth_error(exc: Exception) -> bool:
    code = error_code(exc)
    if code in {400, 401, 403}:
        return True
    text = str(exc).lower()
    return any(x in text for x in ["api key not valid", "invalid api key", "permission denied", "unauthenticated"])


async def async_retry(
    fn: Callable[[], Awaitable],
    attempts: int = 3,
    base_delay: float = 2.0,
):
    last: Exception | None = None
    for i in range(attempts):
        try:
            return await fn()
        except Exception as exc:
            last = exc
            if i == attempts - 1 or not is_retryable(exc):
                raise
            await asyncio.sleep(base_delay * (2**i) + random.random() * 0.25)
    assert last is not None
    raise last
