from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

import mcp.types as types
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


def _load_env() -> None:
    env_path = Path(".env")
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _extract_text(result: types.CallToolResult) -> str:
    for block in result.content:
        if isinstance(block, types.TextContent):
            return block.text
    return ""


async def _call_get_posts(session: ClientSession, arguments: dict[str, Any]) -> dict[str, Any]:
    result = await session.call_tool("get_posts", arguments=arguments)
    full_text = _extract_text(result)
    text_preview = full_text[:500]
    has_expected_keys = ("\"items\"" in full_text) and ("\"raw_page\"" in full_text)

    return {
        "arguments": arguments,
        "is_error": result.isError,
        "has_expected_keys": has_expected_keys,
        "rows": None,
        "text_preview": text_preview,
    }


async def _call_get_capabilities(session: ClientSession) -> dict[str, Any]:
    result = await session.call_tool("get_capabilities", arguments={})
    full_text = _extract_text(result)
    return {
        "is_error": result.isError,
        "has_expected_keys": ("\"supported_filters\"" in full_text) and ("\"error_codes\"" in full_text),
        "text_preview": full_text[:500],
    }


async def main() -> None:
    _load_env()
    token = os.getenv("CRYPTOPANIC_AUTH_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Missing CRYPTOPANIC_AUTH_TOKEN in environment")

    params = StdioServerParameters(
        command="uv",
        args=["run", "crypto-news-mcp"],
        env={"CRYPTOPANIC_AUTH_TOKEN": token},
    )

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [tool.name for tool in tools.tools]
            target_tool = next((tool for tool in tools.tools if tool.name == "get_posts"), None)
            input_schema = target_tool.inputSchema if target_tool else {}
            schema_properties = sorted((input_schema.get("properties") or {}).keys())

            default_result = await _call_get_posts(session, arguments={})
            filtered_result = await _call_get_posts(
                session,
                arguments={"currencies": ["BTC", "ETH"], "news_filter": "hot", "limit": 5},
            )
            capabilities_result = await _call_get_capabilities(session)

    ok_default = (not default_result["is_error"]) and default_result["has_expected_keys"]
    ok_filtered = (not filtered_result["is_error"]) and filtered_result["has_expected_keys"]
    capabilities_ok = (not capabilities_result["is_error"]) and capabilities_result["has_expected_keys"]
    schema_ok = schema_properties == ["currencies", "limit", "news_filter"]
    final_ok = sorted(tool_names) == ["get_capabilities", "get_posts"] and schema_ok and ok_default and ok_filtered and capabilities_ok

    output = {
        "tool_names": tool_names,
        "schema_properties": schema_properties,
        "checks": {
            "default_call": default_result,
            "filtered_call": filtered_result,
            "capabilities_call": capabilities_result,
            "schema_ok": schema_ok,
            "final_ok": final_ok,
        },
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))
    if not final_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
