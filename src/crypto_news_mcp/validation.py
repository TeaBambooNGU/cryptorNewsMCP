from __future__ import annotations

import re

from .config import SUPPORTED_FILTERS, SUPPORTED_KINDS, SUPPORTED_REGIONS
from .errors import CryptoNewsError

_CURRENCY_PATTERN = re.compile(r"^[A-Za-z0-9]{2,10}$")
_MAX_CURRENCIES = 20


def normalize_currencies(currencies: list[str] | None) -> str | None:
    if not currencies:
        return None
    normalized: list[str] = []
    seen: set[str] = set()
    for item in currencies:
        symbol = item.strip().upper()
        if not symbol:
            continue
        if not _CURRENCY_PATTERN.fullmatch(symbol):
            raise CryptoNewsError(
                code="INVALID_PARAMS",
                message=(
                    "Invalid currency symbol "
                    f"'{item}'. Expected 2-10 letters/numbers (e.g. BTC, ETH, SOL)."
                ),
            )
        if symbol in seen:
            continue
        seen.add(symbol)
        normalized.append(symbol)

    if not normalized:
        return None
    if len(normalized) > _MAX_CURRENCIES:
        raise CryptoNewsError(
            code="INVALID_PARAMS",
            message=f"Too many currencies: {len(normalized)}. Maximum is {_MAX_CURRENCIES}.",
        )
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
