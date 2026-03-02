from __future__ import annotations

import os
from dataclasses import dataclass

from .errors import CryptoNewsError

DEFAULT_BASE_URL = "https://cryptopanic.com/api/developer/v2"
DEFAULT_TIMEOUT_SECONDS = 15.0

SUPPORTED_REGIONS = {
    "en",
    "de",
    "nl",
    "es",
    "fr",
    "it",
    "pt",
    "ru",
    "tr",
    "ar",
    "zh",
    "ja",
    "ko",
}

SUPPORTED_FILTERS = {
    "rising",
    "hot",
    "bullish",
    "bearish",
    "important",
    "saved",
    "lol",
}

SUPPORTED_KINDS = {"news", "media", "all"}


@dataclass(frozen=True)
class Settings:
    auth_token: str
    base_url: str = DEFAULT_BASE_URL
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls) -> "Settings":
        auth_token = os.getenv("CRYPTOPANIC_AUTH_TOKEN", "").strip()
        if not auth_token:
            raise CryptoNewsError(
                code="AUTH_FAILED",
                message="Missing env var CRYPTOPANIC_AUTH_TOKEN",
            )

        base_url = os.getenv("CRYPTOPANIC_BASE_URL", DEFAULT_BASE_URL).strip() or DEFAULT_BASE_URL
        timeout_value = os.getenv("CRYPTOPANIC_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)).strip()
        try:
            timeout_seconds = float(timeout_value)
        except ValueError as exc:
            raise CryptoNewsError(
                code="INVALID_PARAMS",
                message="CRYPTOPANIC_TIMEOUT_SECONDS must be a number",
            ) from exc

        if timeout_seconds <= 0:
            raise CryptoNewsError(
                code="INVALID_PARAMS",
                message="CRYPTOPANIC_TIMEOUT_SECONDS must be > 0",
            )

        return cls(
            auth_token=auth_token,
            base_url=base_url.rstrip("/"),
            timeout_seconds=timeout_seconds,
        )
