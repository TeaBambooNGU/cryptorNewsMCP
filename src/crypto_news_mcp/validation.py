from __future__ import annotations

from .config import SUPPORTED_FILTERS, SUPPORTED_KINDS, SUPPORTED_REGIONS
from .errors import CryptoNewsError

MAX_LIMIT = 50
MIN_LIMIT = 1
MAX_LOOKBACK_HOURS = 168
MIN_LOOKBACK_HOURS = 1
MAX_TOP_K = 20
MIN_TOP_K = 1
ALLOWED_BRIEF_HORIZONS = {"intraday", "swing"}


def normalize_currencies(currencies: list[str] | None) -> str | None:
    if not currencies:
        return None
    normalized = [item.strip().upper() for item in currencies if item and item.strip()]
    if not normalized:
        return None
    return ",".join(normalized)


def validate_region(region: str) -> str:
    normalized = region.strip().lower()
    if normalized not in SUPPORTED_REGIONS:
        raise CryptoNewsError(
            code="INVALID_PARAMS",
            message=f"Unsupported region '{region}'. Allowed: {sorted(SUPPORTED_REGIONS)}",
        )
    return normalized


def validate_filter(news_filter: str | None) -> str | None:
    if news_filter is None:
        return None
    normalized = news_filter.strip().lower()
    if not normalized:
        return None
    if normalized not in SUPPORTED_FILTERS:
        raise CryptoNewsError(
            code="INVALID_PARAMS",
            message=f"Unsupported filter '{news_filter}'. Allowed: {sorted(SUPPORTED_FILTERS)}",
        )
    return normalized


def validate_kind(kind: str) -> str:
    normalized = kind.strip().lower()
    if normalized not in SUPPORTED_KINDS:
        raise CryptoNewsError(
            code="INVALID_PARAMS",
            message=f"Unsupported kind '{kind}'. Allowed: {sorted(SUPPORTED_KINDS)}",
        )
    return normalized


def validate_limit(limit: int) -> int:
    if not (MIN_LIMIT <= limit <= MAX_LIMIT):
        raise CryptoNewsError(
            code="INVALID_PARAMS",
            message=f"limit must be between {MIN_LIMIT} and {MAX_LIMIT}",
        )
    return limit


def validate_lookback_hours(lookback_hours: int) -> int:
    if not (MIN_LOOKBACK_HOURS <= lookback_hours <= MAX_LOOKBACK_HOURS):
        raise CryptoNewsError(
            code="INVALID_PARAMS",
            message=f"lookback_hours must be between {MIN_LOOKBACK_HOURS} and {MAX_LOOKBACK_HOURS}",
        )
    return lookback_hours


def validate_top_k(top_k: int) -> int:
    if not (MIN_TOP_K <= top_k <= MAX_TOP_K):
        raise CryptoNewsError(
            code="INVALID_PARAMS",
            message=f"top_k must be between {MIN_TOP_K} and {MAX_TOP_K}",
        )
    return top_k


def validate_horizon(horizon: str) -> str:
    normalized = horizon.strip().lower()
    if normalized not in ALLOWED_BRIEF_HORIZONS:
        raise CryptoNewsError(
            code="INVALID_PARAMS",
            message=f"horizon must be one of {sorted(ALLOWED_BRIEF_HORIZONS)}",
        )
    return normalized
