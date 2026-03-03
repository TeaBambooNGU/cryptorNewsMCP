from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from .config import Settings
from .cryptopanic_client import CryptoPanicClient
from .errors import CryptoNewsError
from .validation import normalize_currencies, validate_filter

mcp = FastMCP("crypto-news-mcp")

NewsFilter = Literal["rising", "hot", "bullish", "bearish", "important", "saved", "lol"]


class ToolQuery(BaseModel):
    currencies: list[str] = Field(default_factory=list, description="实际生效的币种列表（已去重和大写化）")
    news_filter: NewsFilter | None = Field(default=None, description="实际生效的 filter")
    limit: int = Field(description="输出条数上限")
    region: Literal["en"] = Field(default="en", description="服务固定为英文区域")
    kind: Literal["news"] = Field(default="news", description="服务固定为新闻类型")


class ToolSummary(BaseModel):
    upstream_count: int = Field(description="上游响应中的 count 字段")
    returned_count: int = Field(description="本次实际返回给 AI 的条数（受 limit 限制）")
    has_next_page: bool = Field(description="上游是否存在下一页")
    next_page_url: str | None = Field(default=None, description="上游 next URL（如有）")


class NewsBrief(BaseModel):
    id: int | None = Field(default=None, description="新闻 ID")
    title: str | None = Field(default=None, description="新闻标题")
    url: str | None = Field(default=None, description="新闻链接")
    domain: str | None = Field(default=None, description="来源域名")
    published_at: str | None = Field(default=None, description="发布时间（ISO8601）")
    currencies: list[str] = Field(default_factory=list, description="关联币种代码")
    vote_positive: int | None = Field(default=None, description="正向票数")
    vote_negative: int | None = Field(default=None, description="负向票数")
    vote_important: int | None = Field(default=None, description="重要性票数")


class GetPostsResponse(BaseModel):
    query: ToolQuery
    summary: ToolSummary
    items: list[NewsBrief] = Field(default_factory=list, description="面向 AI 的精简新闻列表")
    raw_page: dict[str, Any] = Field(description="上游分页原始响应（results 已按 limit 截断）")


class ToolCapabilities(BaseModel):
    server_name: str = Field(description="MCP server 名称")
    tool_name: Literal["get_posts"] = Field(description="可用主工具")
    readonly: bool = Field(description="是否只读")
    defaults: dict[str, Any] = Field(description="工具固定默认行为")
    supported_filters: list[NewsFilter] = Field(description="允许的 news_filter 取值")
    input_examples: list[dict[str, Any]] = Field(description="可直接复用的调用示例")
    error_codes: list[str] = Field(description="统一错误码")


@lru_cache(maxsize=1)
def _client() -> CryptoPanicClient:
    settings = Settings.from_env()
    return CryptoPanicClient(settings=settings)


def _raise_tool_error(exc: CryptoNewsError) -> None:
    raise RuntimeError(f"[{exc.code}] {exc.message}") from exc


def _as_int(value: Any) -> int | None:
    return value if isinstance(value, int) else None


def _as_str(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _build_news_briefs(results: list[dict[str, Any]]) -> list[NewsBrief]:
    briefs: list[NewsBrief] = []
    for item in results:
        raw_currencies = item.get("currencies")
        currencies: list[str] = []
        if isinstance(raw_currencies, list):
            for raw_currency in raw_currencies:
                if isinstance(raw_currency, dict):
                    code = raw_currency.get("code")
                    if isinstance(code, str) and code.strip():
                        currencies.append(code.strip().upper())
        votes = item.get("votes") if isinstance(item.get("votes"), dict) else {}
        source = item.get("source") if isinstance(item.get("source"), dict) else {}
        briefs.append(
            NewsBrief(
                id=_as_int(item.get("id")),
                title=_as_str(item.get("title")),
                url=_as_str(item.get("url")),
                domain=_as_str(source.get("domain")),
                published_at=_as_str(item.get("published_at")),
                currencies=currencies,
                vote_positive=_as_int(votes.get("positive")),
                vote_negative=_as_int(votes.get("negative")),
                vote_important=_as_int(votes.get("important")),
            )
        )
    return briefs


@mcp.tool()
def get_posts(
    currencies: Annotated[
        list[str] | None,
        Field(
            default=None,
            description="可选币种列表（2-10 位字母/数字），例如 ['BTC', 'ETH']。会自动去重并转大写。",
        ),
    ] = None,
    news_filter: Annotated[
        NewsFilter | None,
        Field(
            default=None,
            description="可选新闻过滤器：rising/hot/bullish/bearish/important/saved/lol。",
        ),
    ] = None,
    limit: Annotated[
        int,
        Field(
            default=10,
            ge=1,
            le=50,
            description="返回给 AI 的新闻条数上限（1-50），用于控制上下文长度。",
        ),
    ] = 10,
) -> GetPostsResponse:
    """
    获取加密货币新闻并返回 AI 友好的结构化摘要。
    固定行为：public=true、kind=news、region=en；仅支持只读查询。
    """
    try:
        normalized_filter = validate_filter(news_filter)
        normalized_currencies = normalize_currencies(currencies)
        payload = _client().get_posts(
            public_mode=True,
            region="en",
            kind="news",
            currencies=normalized_currencies,
            news_filter=normalized_filter,
            following=False,
        )
        raw_results = payload.get("results")
        result_items = raw_results if isinstance(raw_results, list) else []
        limited_results = [item for item in result_items[:limit] if isinstance(item, dict)]
        currency_list = normalized_currencies.split(",") if normalized_currencies else []
        return GetPostsResponse(
            query=ToolQuery(
                currencies=currency_list,
                news_filter=normalized_filter,
                limit=limit,
            ),
            summary=ToolSummary(
                upstream_count=payload.get("count", 0) if isinstance(payload.get("count"), int) else 0,
                returned_count=len(limited_results),
                has_next_page=bool(payload.get("next")),
                next_page_url=_as_str(payload.get("next")),
            ),
            items=_build_news_briefs(limited_results),
            raw_page={
                "count": payload.get("count"),
                "next": payload.get("next"),
                "previous": payload.get("previous"),
                "results": limited_results,
            },
        )
    except CryptoNewsError as exc:
        _raise_tool_error(exc)
    except Exception as exc:  # pragma: no cover
        _raise_tool_error(CryptoNewsError(code="UPSTREAM_ERROR", message=f"Unexpected failure: {exc}"))


@mcp.tool()
def get_capabilities() -> ToolCapabilities:
    """
    返回本 MCP 服务的工具能力、固定行为和可用参数，帮助 AI 先理解再调用。
    该工具只读，不访问上游接口。
    """
    return ToolCapabilities(
        server_name="crypto-news-mcp",
        tool_name="get_posts",
        readonly=True,
        defaults={
            "public": True,
            "kind": "news",
            "region": "en",
            "limit": 10,
        },
        supported_filters=["rising", "hot", "bullish", "bearish", "important", "saved", "lol"],
        input_examples=[
            {"currencies": ["BTC", "ETH"], "news_filter": "hot", "limit": 8},
            {"currencies": ["SOL"], "news_filter": "bullish", "limit": 5},
            {"news_filter": "important", "limit": 10},
        ],
        error_codes=["INVALID_PARAMS", "AUTH_FAILED", "RATE_LIMITED", "UPSTREAM_ERROR"],
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
