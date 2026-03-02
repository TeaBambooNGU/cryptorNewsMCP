from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from .models import normalize_post

SOURCE_WEIGHT_MAP = {
    "reuters.com": 1.2,
    "bloomberg.com": 1.2,
    "wsj.com": 1.15,
    "ft.com": 1.15,
    "coindesk.com": 1.1,
    "theblock.co": 1.1,
    "decrypt.co": 1.05,
    "cointelegraph.com": 1.0,
}

CATALYST_KEYWORDS = {
    "regulation": {"sec", "cftc", "regulation", "lawsuit", "compliance", "ban", "approval"},
    "etf": {"etf", "inflow", "outflow", "spot etf"},
    "exchange": {"binance", "coinbase", "kraken", "listing", "delist", "exchange"},
    "security": {"hack", "exploit", "breach", "drain", "attack", "vulnerability", "phishing"},
    "macro": {"cpi", "inflation", "fomc", "fed", "rates", "payroll", "macro", "yield"},
    "network": {"upgrade", "fork", "halving", "mainnet", "testnet"},
    "adoption": {"treasury", "reserve", "partnership", "adoption", "institution", "integration"},
}

EVENT_BONUS = {
    "etf": 2.0,
    "regulation": 2.0,
    "security": 2.5,
    "macro": 1.5,
    "exchange": 1.2,
    "network": 1.0,
    "adoption": 1.0,
    "general": 0.0,
}


@dataclass
class ScoredSignal:
    score: float
    sentiment: str
    confidence: float
    event_type: str
    item: dict[str, Any]


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _hours_since(published_at: str | None, now: datetime) -> float | None:
    parsed = _parse_iso_datetime(published_at)
    if parsed is None:
        return None
    delta = now - parsed
    return max(delta.total_seconds() / 3600.0, 0.0)


def _classify_event_type(title: str | None) -> str:
    text = (title or "").lower()
    for event_type, keywords in CATALYST_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            return event_type
    return "general"


def _source_weight(domain: str | None) -> float:
    if not domain:
        return 0.95
    lowered = domain.lower()
    for known_domain, weight in SOURCE_WEIGHT_MAP.items():
        if known_domain in lowered:
            return weight
    return 1.0


def _signal_sentiment(score: float) -> str:
    if score >= 10:
        return "strong_positive"
    if score >= 3:
        return "positive"
    if score <= -5:
        return "strong_negative"
    if score <= -1:
        return "negative"
    return "neutral"


def _signal_confidence(
    *,
    positive_votes: int,
    negative_votes: int,
    important_votes: int,
    hours_since: float | None,
    domain: str | None,
) -> float:
    vote_intensity = min(abs(positive_votes - negative_votes) / 12.0, 0.45)
    importance = min(important_votes / 8.0, 0.3)
    recency = 0.15
    if hours_since is not None:
        recency = max(0.03, 0.2 - min(hours_since, 72.0) / 72.0 * 0.17)
    source_bonus = 0.1 if _source_weight(domain) >= 1.1 else 0.05
    return round(min(vote_intensity + importance + recency + source_bonus, 0.95), 3)


def _compute_signal(
    post: dict[str, Any],
    *,
    now: datetime,
    target_currencies: set[str] | None,
) -> ScoredSignal:
    normalized = normalize_post(post)
    votes = post.get("votes") if isinstance(post.get("votes"), dict) else {}
    positive_votes = int(votes.get("positive", 0) or 0)
    negative_votes = int(votes.get("negative", 0) or 0)
    important_votes = int(votes.get("important", 0) or 0)

    base_score = positive_votes - negative_votes + important_votes * 2
    event_type = _classify_event_type(normalized.get("title"))
    event_bonus = EVENT_BONUS.get(event_type, 0.0)
    hours = _hours_since(normalized.get("published_at"), now)
    time_decay = 1.0 if hours is None else max(0.35, 1.0 - min(hours, 72.0) / 72.0 * 0.65)
    source_mul = _source_weight(normalized.get("domain"))

    relevance_bonus = 0.0
    if target_currencies:
        item_currencies = set(normalized.get("currencies", []))
        if target_currencies & item_currencies:
            relevance_bonus = 1.5

    signal_score = round((base_score + event_bonus + relevance_bonus) * time_decay * source_mul, 3)
    sentiment = _signal_sentiment(signal_score)
    confidence = _signal_confidence(
        positive_votes=positive_votes,
        negative_votes=negative_votes,
        important_votes=important_votes,
        hours_since=hours,
        domain=normalized.get("domain"),
    )

    signal_item = {
        "id": normalized.get("id"),
        "title": normalized.get("title"),
        "url": normalized.get("url"),
        "published_at": normalized.get("published_at"),
        "source": normalized.get("source"),
        "domain": normalized.get("domain"),
        "currencies": normalized.get("currencies"),
        "event_type": event_type,
        "latency_minutes": None if hours is None else round(hours * 60.0, 2),
        "signal_score": signal_score,
        "sentiment": sentiment,
        "confidence": confidence,
        "evidence": {
            "votes": {
                "positive": positive_votes,
                "negative": negative_votes,
                "important": important_votes,
            },
            "source_weight": source_mul,
            "time_decay": round(time_decay, 3),
            "event_bonus": event_bonus,
            "relevance_bonus": relevance_bonus,
        },
    }
    return ScoredSignal(
        score=signal_score,
        sentiment=sentiment,
        confidence=confidence,
        event_type=event_type,
        item=signal_item,
    )


def _within_lookback(published_at: str | None, *, now: datetime, lookback_hours: int) -> bool:
    parsed = _parse_iso_datetime(published_at)
    if parsed is None:
        return True
    return parsed >= now - timedelta(hours=lookback_hours)


def _dedupe_posts(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for post in posts:
        title = str(post.get("title", "")).strip().lower()
        url = str(post.get("url", "")).strip().lower()
        key = f"{title}|{url}"
        if key in seen:
            continue
        seen.add(key)
        deduped.append(post)
    return deduped


def build_research_signals(
    posts: list[dict[str, Any]],
    *,
    currencies: list[str] | None,
    lookback_hours: int,
    min_score: float,
    top_k: int,
    now: datetime | None = None,
) -> dict[str, Any]:
    current = now or datetime.now(timezone.utc)
    normalized_currencies = {item.strip().upper() for item in (currencies or []) if item and item.strip()}
    filtered = [
        post
        for post in posts
        if isinstance(post, dict) and _within_lookback(post.get("published_at"), now=current, lookback_hours=lookback_hours)
    ]
    deduped = _dedupe_posts(filtered)

    scored = [
        _compute_signal(post, now=current, target_currencies=normalized_currencies or None)
        for post in deduped
    ]
    scored = [item for item in scored if item.score >= min_score]
    scored.sort(key=lambda item: (item.score, item.confidence), reverse=True)
    top_items = scored[:top_k]

    return {
        "generated_at": current.isoformat(),
        "lookback_hours": lookback_hours,
        "min_score": min_score,
        "currencies": sorted(normalized_currencies),
        "count": len(top_items),
        "items": [item.item for item in top_items],
    }


def build_catalyst_watchlist(
    signals: list[dict[str, Any]],
    *,
    currencies: list[str] | None,
    top_k: int,
) -> dict[str, Any]:
    target = {item.strip().upper() for item in (currencies or []) if item and item.strip()}
    grouped: dict[str, list[dict[str, Any]]] = {}

    for signal in signals:
        signal_currencies = signal.get("currencies") or []
        if not isinstance(signal_currencies, list):
            continue
        selected = [code for code in signal_currencies if isinstance(code, str)]
        if target:
            selected = [code for code in selected if code in target]
        for code in selected:
            grouped.setdefault(code, []).append(
                {
                    "title": signal.get("title"),
                    "event_type": signal.get("event_type"),
                    "sentiment": signal.get("sentiment"),
                    "signal_score": signal.get("signal_score"),
                    "confidence": signal.get("confidence"),
                    "published_at": signal.get("published_at"),
                    "url": signal.get("url"),
                }
            )

    watchlist: list[dict[str, Any]] = []
    for code, entries in grouped.items():
        sorted_entries = sorted(
            entries,
            key=lambda item: (float(item.get("signal_score", 0.0)), float(item.get("confidence", 0.0))),
            reverse=True,
        )
        top_entries = sorted_entries[:top_k]
        event_mix: dict[str, int] = {}
        for entry in top_entries:
            event_type = str(entry.get("event_type", "general"))
            event_mix[event_type] = event_mix.get(event_type, 0) + 1
        watchlist.append(
            {
                "currency": code,
                "top_signals": top_entries,
                "event_mix": event_mix,
            }
        )
    watchlist.sort(key=lambda item: item["currency"])

    return {"count": len(watchlist), "items": watchlist}


def build_market_brief_from_signals(
    signals: list[dict[str, Any]],
    *,
    horizon: str,
) -> dict[str, Any]:
    sorted_signals = sorted(
        signals,
        key=lambda item: float(item.get("signal_score", 0.0)),
        reverse=True,
    )
    bullish = [item for item in sorted_signals if float(item.get("signal_score", 0.0)) >= 3][:5]
    bearish = [item for item in sorted_signals if float(item.get("signal_score", 0.0)) <= -1][:5]
    risks = [
        item
        for item in sorted_signals
        if item.get("event_type") in {"security", "regulation", "macro"} and float(item.get("signal_score", 0.0)) <= 1
    ][:5]
    watch_next = sorted_signals[:5]

    return {
        "horizon": horizon,
        "signal_coverage": len(sorted_signals),
        "bull_case": [
            {
                "title": item.get("title"),
                "event_type": item.get("event_type"),
                "signal_score": item.get("signal_score"),
                "confidence": item.get("confidence"),
                "url": item.get("url"),
            }
            for item in bullish
        ],
        "bear_case": [
            {
                "title": item.get("title"),
                "event_type": item.get("event_type"),
                "signal_score": item.get("signal_score"),
                "confidence": item.get("confidence"),
                "url": item.get("url"),
            }
            for item in bearish
        ],
        "key_risks": [
            {
                "title": item.get("title"),
                "event_type": item.get("event_type"),
                "signal_score": item.get("signal_score"),
                "url": item.get("url"),
            }
            for item in risks
        ],
        "what_to_watch_next_24h": [
            {
                "title": item.get("title"),
                "event_type": item.get("event_type"),
                "sentiment": item.get("sentiment"),
                "signal_score": item.get("signal_score"),
                "published_at": item.get("published_at"),
            }
            for item in watch_next
        ],
    }
