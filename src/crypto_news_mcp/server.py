from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from mcp.server.fastmcp import FastMCP

from .config import Settings
from .cryptopanic_client import CryptoPanicClient
from .errors import CryptoNewsError
from .models import build_digest_item, normalize_post
from .research import (
    build_catalyst_watchlist,
    build_market_brief_from_signals,
    build_research_signals,
)
from .validation import (
    normalize_currencies,
    validate_filter,
    validate_horizon,
    validate_kind,
    validate_limit,
    validate_lookback_hours,
    validate_region,
    validate_top_k,
)

mcp = FastMCP("crypto-news-mcp")


@lru_cache(maxsize=1)
def _client() -> CryptoPanicClient:
    settings = Settings.from_env()
    return CryptoPanicClient(settings=settings)


def _raise_tool_error(exc: CryptoNewsError) -> None:
    raise RuntimeError(f"[{exc.code}] {exc.message}") from exc


def _fetch_posts(
    *,
    public_mode: bool,
    currencies: list[str] | None,
    region: str,
    news_filter: str | None,
    kind: str,
    following: bool,
) -> dict[str, Any]:
    try:
        if public_mode and following:
            raise CryptoNewsError(
                code="INVALID_PARAMS",
                message="following=true is only allowed in private mode (public_mode=false)",
            )
        return _client().get_posts(
            public_mode=public_mode,
            currencies=normalize_currencies(currencies),
            region=validate_region(region),
            news_filter=validate_filter(news_filter),
            kind=validate_kind(kind),
            following=following,
        )
    except CryptoNewsError as exc:
        _raise_tool_error(exc)
    except Exception as exc:  # pragma: no cover
        _raise_tool_error(
            CryptoNewsError(code="UPSTREAM_ERROR", message=f"Unexpected failure: {exc}")
        )


def _raw_posts(
    *,
    public_mode: bool,
    currencies: list[str] | None,
    region: str,
    news_filter: str | None,
    kind: str,
    following: bool,
) -> list[dict[str, Any]]:
    payload = _fetch_posts(
        public_mode=public_mode,
        currencies=currencies,
        region=region,
        news_filter=news_filter,
        kind=kind,
        following=following,
    )
    return [post for post in payload.get("results", []) if isinstance(post, dict)]


@mcp.tool()
def get_news_posts(
    currencies: list[str] | None = None,
    region: str = "en",
    news_filter: str | None = None,
    kind: str = "all",
    following: bool = False,
    public_mode: bool = False,
    limit: int = 20,
) -> dict[str, Any]:
    """
    获取 CryptoPanic 新闻列表（只读）。

    参数:
      - currencies: 例如 ["BTC","ETH"]
      - region: 语言区域，默认 en
      - news_filter: rising/hot/bullish/bearish/important/saved/lol
      - kind: news/media/all
      - following: 仅 private 模式可用
      - public_mode: 是否启用 public=true
      - limit: 返回条数上限，1-50
    """
    limit = validate_limit(limit)
    payload = _fetch_posts(
        public_mode=public_mode,
        currencies=currencies,
        region=region,
        news_filter=news_filter,
        kind=kind,
        following=following,
    )
    posts = payload.get("results", [])[:limit]
    normalized_posts = [normalize_post(post) for post in posts if isinstance(post, dict)]
    return {
        "mode": "public" if public_mode else "private",
        "total_available": payload.get("count"),
        "returned": len(normalized_posts),
        "next": payload.get("next"),
        "previous": payload.get("previous"),
        "items": normalized_posts,
    }


@mcp.tool()
def get_news_digest(
    currencies: list[str] | None = None,
    region: str = "en",
    news_filter: str | None = None,
    kind: str = "news",
    public_mode: bool = False,
    limit: int = 10,
) -> dict[str, Any]:
    """
    获取面向投研代理的新闻摘要（只读）。

    输出为精简条目，包含标题、来源、发布时间、币种与信号分。
    """
    limit = validate_limit(limit)
    payload = _fetch_posts(
        public_mode=public_mode,
        currencies=currencies,
        region=region,
        news_filter=news_filter,
        kind=kind,
        following=False,
    )
    posts = payload.get("results", [])[:limit]
    digest_items = [build_digest_item(post) for post in posts if isinstance(post, dict)]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "public" if public_mode else "private",
        "count": len(digest_items),
        "items": digest_items,
    }


@mcp.tool()
def health_check(public_mode: bool = False) -> dict[str, Any]:
    """
    检查服务可用性与上游连通性（只读）。
    """
    payload = _fetch_posts(
        public_mode=public_mode,
        currencies=None,
        region="en",
        news_filter=None,
        kind="news",
        following=False,
    )
    return {
        "status": "ok",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "mode": "public" if public_mode else "private",
        "upstream_total_available": payload.get("count"),
    }


@mcp.tool()
def get_research_signals(
    currencies: list[str] | None = None,
    region: str = "en",
    news_filter: str | None = None,
    kind: str = "all",
    public_mode: bool = False,
    lookback_hours: int = 24,
    min_score: float = 0.0,
    top_k: int = 10,
) -> dict[str, Any]:
    """
    生成可直接用于投研/策略链路的结构化新闻信号（只读）。
    """
    lookback_hours = validate_lookback_hours(lookback_hours)
    top_k = validate_top_k(top_k)
    posts = _raw_posts(
        public_mode=public_mode,
        currencies=currencies,
        region=region,
        news_filter=news_filter,
        kind=kind,
        following=False,
    )
    signals = build_research_signals(
        posts,
        currencies=currencies,
        lookback_hours=lookback_hours,
        min_score=min_score,
        top_k=top_k,
    )
    signals["mode"] = "public" if public_mode else "private"
    return signals


@mcp.tool()
def get_catalyst_watchlist(
    currencies: list[str] | None = None,
    region: str = "en",
    public_mode: bool = False,
    lookback_hours: int = 48,
    top_k: int = 5,
) -> dict[str, Any]:
    """
    按币种聚合催化剂事件清单（只读）。
    """
    lookback_hours = validate_lookback_hours(lookback_hours)
    top_k = validate_top_k(top_k)
    posts = _raw_posts(
        public_mode=public_mode,
        currencies=currencies,
        region=region,
        news_filter=None,
        kind="all",
        following=False,
    )
    signals_payload = build_research_signals(
        posts,
        currencies=currencies,
        lookback_hours=lookback_hours,
        min_score=-9999.0,
        top_k=50,
    )
    watchlist = build_catalyst_watchlist(signals_payload["items"], currencies=currencies, top_k=top_k)
    return {
        "generated_at": signals_payload["generated_at"],
        "lookback_hours": lookback_hours,
        "mode": "public" if public_mode else "private",
        **watchlist,
    }


@mcp.tool()
def build_market_brief(
    currencies: list[str] | None = None,
    region: str = "en",
    public_mode: bool = False,
    horizon: str = "intraday",
) -> dict[str, Any]:
    """
    生成可直接给投研 Agent 使用的市场简报（只读）。
    """
    horizon = validate_horizon(horizon)
    lookback_hours = 24 if horizon == "intraday" else 72
    posts = _raw_posts(
        public_mode=public_mode,
        currencies=currencies,
        region=region,
        news_filter=None,
        kind="all",
        following=False,
    )
    signals_payload = build_research_signals(
        posts,
        currencies=currencies,
        lookback_hours=lookback_hours,
        min_score=-9999.0,
        top_k=30,
    )
    brief = build_market_brief_from_signals(signals_payload["items"], horizon=horizon)
    return {
        "generated_at": signals_payload["generated_at"],
        "mode": "public" if public_mode else "private",
        "currencies": signals_payload["currencies"],
        **brief,
    }


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
