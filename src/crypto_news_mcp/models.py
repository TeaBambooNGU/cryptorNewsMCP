from __future__ import annotations

from typing import Any


def _extract_source(post: dict[str, Any]) -> str | None:
    source = post.get("source")
    if isinstance(source, dict):
        title = source.get("title")
        if isinstance(title, str) and title.strip():
            return title.strip()
        domain = source.get("domain")
        if isinstance(domain, str) and domain.strip():
            return domain.strip()
    return None


def _extract_currency_codes(post: dict[str, Any]) -> list[str]:
    items = post.get("currencies")
    if not isinstance(items, list):
        return []
    codes: list[str] = []
    for item in items:
        if isinstance(item, dict):
            code = item.get("code")
            if isinstance(code, str) and code.strip():
                codes.append(code.strip().upper())
    return codes


def normalize_post(post: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": post.get("id"),
        "title": post.get("title"),
        "url": post.get("url"),
        "published_at": post.get("published_at"),
        "created_at": post.get("created_at"),
        "domain": post.get("domain"),
        "kind": post.get("kind"),
        "source": _extract_source(post),
        "currencies": _extract_currency_codes(post),
    }


def build_digest_item(post: dict[str, Any]) -> dict[str, Any]:
    normalized = normalize_post(post)
    votes = post.get("votes") if isinstance(post.get("votes"), dict) else {}
    positive = int(votes.get("positive", 0) or 0)
    negative = int(votes.get("negative", 0) or 0)
    important = int(votes.get("important", 0) or 0)
    score = positive - negative + important * 2

    if score >= 8:
        sentiment = "strong_positive"
    elif score >= 2:
        sentiment = "positive"
    elif score <= -3:
        sentiment = "negative"
    else:
        sentiment = "neutral"

    return {
        "id": normalized["id"],
        "title": normalized["title"],
        "url": normalized["url"],
        "published_at": normalized["published_at"],
        "source": normalized["source"],
        "currencies": normalized["currencies"],
        "signal_score": score,
        "sentiment_hint": sentiment,
    }
