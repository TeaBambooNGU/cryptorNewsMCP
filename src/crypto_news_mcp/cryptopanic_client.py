from __future__ import annotations

from typing import Any

import httpx

from .config import Settings
from .errors import CryptoNewsError


class CryptoPanicClient:
    def __init__(self, settings: Settings, http_client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._own_client = http_client is None
        self._client = http_client or httpx.Client(timeout=settings.timeout_seconds)

    def close(self) -> None:
        if self._own_client:
            self._client.close()

    def build_query_params(
        self,
        *,
        public_mode: bool = False,
        currencies: str | None = None,
        region: str | None = None,
        news_filter: str | None = None,
        kind: str | None = None,
        following: bool | None = None,
    ) -> dict[str, str]:
        params: dict[str, str] = {"auth_token": self._settings.auth_token}
        if public_mode:
            params["public"] = "true"
        if currencies:
            params["currencies"] = currencies
        if region:
            params["regions"] = region
        if news_filter:
            params["filter"] = news_filter
        # CryptoPanic treats missing kind as "all"; explicitly passing all can trigger 500 intermittently.
        if kind and kind != "all":
            params["kind"] = kind
        if following:
            params["following"] = "true"
        return params

    def get_posts(
        self,
        *,
        public_mode: bool = False,
        currencies: str | None = None,
        region: str = "en",
        news_filter: str | None = None,
        kind: str = "all",
        following: bool = False,
    ) -> dict[str, Any]:
        params = self.build_query_params(
            public_mode=public_mode,
            currencies=currencies,
            region=region,
            news_filter=news_filter,
            kind=kind,
            following=following,
        )
        try:
            response = self._client.get(f"{self._settings.base_url}/posts/", params=params)
        except httpx.HTTPError as exc:
            raise CryptoNewsError(
                code="UPSTREAM_ERROR",
                message=f"Failed to reach CryptoPanic: {exc}",
            ) from exc

        payload = self._parse_response_json(response)
        if response.status_code in (401, 403):
            message = self._extract_error_message(payload, fallback="Authentication failed")
            raise CryptoNewsError(code="AUTH_FAILED", message=message, status_code=response.status_code)
        if response.status_code == 429:
            message = self._extract_error_message(payload, fallback="Rate limited by upstream API")
            raise CryptoNewsError(code="RATE_LIMITED", message=message, status_code=response.status_code)
        if response.is_error:
            message = self._extract_error_message(
                payload,
                fallback=self._build_http_error_message(response, "Upstream API request failed"),
            )
            raise CryptoNewsError(code="UPSTREAM_ERROR", message=message, status_code=response.status_code)

        if isinstance(payload, dict) and payload.get("error"):
            message = self._extract_error_message(payload, fallback="Upstream API returned an error")
            raise CryptoNewsError(code="UPSTREAM_ERROR", message=message, status_code=response.status_code)

        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise CryptoNewsError(
                code="UPSTREAM_ERROR",
                message="Unexpected API response format",
                status_code=response.status_code,
            )

        return payload

    @staticmethod
    def _parse_response_json(response: httpx.Response) -> dict[str, Any] | list[Any] | None:
        try:
            return response.json()
        except ValueError:
            return None

    @staticmethod
    def _extract_error_message(payload: dict[str, Any] | list[Any] | None, *, fallback: str) -> str:
        if isinstance(payload, dict):
            raw = payload.get("error") or payload.get("detail")
            if isinstance(raw, str) and raw.strip():
                return raw.strip()
        return fallback

    @staticmethod
    def _build_http_error_message(response: httpx.Response, prefix: str) -> str:
        body_text = response.text.strip()
        if len(body_text) > 240:
            body_text = body_text[:240] + "...(truncated)"
        if body_text:
            return f"{prefix} (status={response.status_code}, body={body_text})"
        return f"{prefix} (status={response.status_code})"
