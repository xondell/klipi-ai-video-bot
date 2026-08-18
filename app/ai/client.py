from __future__ import annotations


class GoogleClient:
    """Small wrapper around google-genai with production-safe retry defaults.

    Gemini occasionally returns transient 408/429/5xx errors while a model is
    overloaded. Configure the SDK retry policy once at the client boundary so
    every audio/reasoning/image request gets the same behavior.
    """

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required")

        from google import genai
        from google.genai import types

        retry_options = types.HttpRetryOptions(
            attempts=5,
            initial_delay=1.0,
            max_delay=12.0,
            exp_base=2.0,
            jitter=1.0,
            http_status_codes=[408, 429, 500, 502, 503, 504],
        )
        http_options = types.HttpOptions(
            timeout=180_000,
            retry_options=retry_options,
        )
        self.client = genai.Client(api_key=api_key, http_options=http_options)
