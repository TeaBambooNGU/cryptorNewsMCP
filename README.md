# crypto-news-mcp

面向加密市场投研 Agent 的 MCP Server（Python + uv），对接 CryptoPanic `GET /posts/` 新闻接口并暴露为可调用 tools。

## 1. 能力边界

- 仅提供**只读**能力，不执行任何写操作。
- 数据源固定为 CryptoPanic Developer API：
  - Base URL: `https://cryptopanic.com/api/developer/v2`
  - Endpoint: `GET /posts/`
- 传输方式：`stdio`（本地集成到 Codex / Claude Code）。

## 2. 前置依赖

- Python `>=3.11`
- [uv](https://docs.astral.sh/uv/)

## 3. 快速开始

```bash
uv venv
uv sync
cp .env.example .env
```

配置环境变量（至少要有 token）：

```bash
export CRYPTOPANIC_AUTH_TOKEN="你的 token"
```

启动 MCP Server（stdio）：

```bash
uv run crypto-news-mcp
```

## 4. Tool 清单

### 4.1 `get_news_posts`

按条件拉取新闻原始列表，返回标准化字段。

输入参数：

- `currencies?: string[]` 示例 `["BTC", "ETH"]`
- `region?: string` 默认 `en`
- `news_filter?: string` 可选值：`rising|hot|bullish|bearish|important|saved|lol`
- `kind?: string` 可选值：`news|media|all`，默认 `all`
- `following?: boolean` 默认 `false`（仅 private 模式可用）
- `public_mode?: boolean` 默认 `false`
- `limit?: number` 范围 `1..50`，默认 `20`

输出结构（示例字段）：

- `mode`
- `total_available`
- `returned`
- `next` / `previous`
- `items[]`（`id/title/url/published_at/source/currencies/...`）

### 4.2 `get_news_digest`

返回更适合投研链路消费的简版摘要。

输入参数：

- 与 `get_news_posts` 基本一致（不含 `following`）
- `kind` 默认 `news`
- `limit` 默认 `10`

输出结构（示例字段）：

- `generated_at`
- `count`
- `items[]`（`title/source/published_at/currencies/signal_score/sentiment_hint/url`）

### 4.3 `health_check`

快速检查 token 与上游连通性。

输入参数：

- `public_mode?: boolean` 默认 `false`

输出结构：

- `status`（`ok`）
- `checked_at`
- `mode`
- `upstream_total_available`

### 4.4 `get_research_signals`（投研专用）

输出面向策略链路消费的结构化信号，强调可解释性（含证据字段）。

输入参数：

- `currencies?: string[]`
- `region?: string` 默认 `en`
- `news_filter?: string`
- `kind?: string` 默认 `all`
- `public_mode?: boolean` 默认 `false`
- `lookback_hours?: number` 范围 `1..168`，默认 `24`
- `min_score?: number` 默认 `0`
- `top_k?: number` 范围 `1..20`，默认 `10`

输出关键字段：

- `items[].event_type`（如 `regulation/etf/security/macro`）
- `items[].signal_score`
- `items[].sentiment`
- `items[].confidence`
- `items[].evidence`（votes/source_weight/time_decay/event_bonus/relevance_bonus）
- `items[].latency_minutes`

### 4.5 `get_catalyst_watchlist`（投研专用）

按币种聚合催化剂事件。

输入参数：

- `currencies?: string[]`
- `region?: string` 默认 `en`
- `public_mode?: boolean` 默认 `false`
- `lookback_hours?: number` 范围 `1..168`，默认 `48`
- `top_k?: number` 范围 `1..20`，默认 `5`

输出关键字段：

- `items[].currency`
- `items[].top_signals[]`
- `items[].event_mix`（事件类型分布）

### 4.6 `build_market_brief`（投研专用）

生成可直接给 Agent 消费的市场简报结构。

输入参数：

- `currencies?: string[]`
- `region?: string` 默认 `en`
- `public_mode?: boolean` 默认 `false`
- `horizon?: string` 可选 `intraday|swing`

输出关键字段：

- `bull_case`
- `bear_case`
- `key_risks`
- `what_to_watch_next_24h`

## 5. 错误语义

tools 抛错统一包含业务码前缀：

- `INVALID_PARAMS`：参数非法（如 `kind/region/limit` 不合法）
- `AUTH_FAILED`：鉴权失败（token 缺失或无效）
- `RATE_LIMITED`：上游限流（HTTP 429）
- `UPSTREAM_ERROR`：上游错误/网络错误/响应格式异常

## 6. 安全与认证

- 使用环境变量 `CRYPTOPANIC_AUTH_TOKEN`，不要把 token 硬编码到源码或提交到 Git。
- 建议在生产侧加调用频率限制与上游响应缓存（特别是高并发 agent 场景）。

## 7. 客户端接入示例

> 以下示例按常见 MCP 配置格式给出，按你的客户端版本做微调即可。

### 7.1 Codex

```toml
[mcp_servers.crypto-news-mcp]
command = "uv"
args = ["run", "crypto-news-mcp"]
cwd = "/Users/teabamboo/Documents/AIplusLLM/cryptorNewsMCP"

[mcp_servers.crypto-news-mcp.env]
CRYPTOPANIC_AUTH_TOKEN = "your_token"
```

### 7.2 Claude Code

```json
{
  "mcpServers": {
    "crypto-news-mcp": {
      "command": "uv",
      "args": ["run", "crypto-news-mcp"],
      "cwd": "/Users/teabamboo/Documents/AIplusLLM/cryptorNewsMCP",
      "env": {
        "CRYPTOPANIC_AUTH_TOKEN": "your_token"
      }
    }
  }
}
```

## 8. 开发与测试

安装依赖：

```bash
uv sync
```

运行测试：

```bash
uv run python -m unittest discover -s tests -p "test_*.py" -v
```

本地直接运行服务：

```bash
uv run crypto-news-mcp
```

## 9. 常见故障排查

- 启动即报 `AUTH_FAILED`：检查 `CRYPTOPANIC_AUTH_TOKEN` 是否已注入当前终端会话。
- `RATE_LIMITED`：降低调用频率并在 Agent 侧引入缓存。
- `UPSTREAM_ERROR`：先用 curl 验证 API 可达性，再检查网络代理与超时配置。
