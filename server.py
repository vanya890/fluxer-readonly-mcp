from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

import httpx
from mcp.server.fastmcp import FastMCP


ORIGIN = "https://fluxer.com"
DEFAULT_TOKEN_FILE = Path.home() / ".config" / "magpie" / "secrets" / "fluxer.token"
TOKEN_FILE = Path(os.environ.get("FLUXER_TOKEN_FILE", str(DEFAULT_TOKEN_FILE)))

READ_ONLY_ANNOTATIONS = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": True,
}

_EXACT_GET_ROUTES = {
    "/users/@me/guilds",
    "/users/@me/channels",
}
_PATTERN_GET_ROUTES = (
    re.compile(r"^/guilds/[0-9]{1,25}/channels$"),
    re.compile(r"^/channels/[0-9]{1,25}/messages$"),
    re.compile(r"^/channels/[0-9]{1,25}/messages/[0-9]{1,25}$"),
)


def validate_snowflake(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,25}", value):
        raise ValueError("ID must contain only 1–25 digits.")
    return value


def assert_read_only_request(method: str, path: str) -> None:
    if method == "POST" and path == "/search/messages":
        return
    if method == "GET" and (
        path in _EXACT_GET_ROUTES
        or any(pattern.fullmatch(path) for pattern in _PATTERN_GET_ROUTES)
    ):
        return
    raise PermissionError("Read-only policy rejected this HTTP method or API route.")


def validate_api_base_url(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Fluxer discovery did not provide an API URL.")

    try:
        parsed = urlsplit(value)
        hostname = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError:
        raise ValueError("Fluxer discovery returned an invalid API URL.") from None

    is_fluxer_host = hostname == "fluxer.com" or hostname.endswith(".fluxer.com")
    if (
        parsed.scheme != "https"
        or not is_fluxer_host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or port not in (None, 443)
    ):
        raise ValueError("Refusing to send the Fluxer token to an untrusted API URL.")

    path = parsed.path.rstrip("/")
    return f"https://{hostname}{path}"


def read_token() -> str:
    token = os.environ.get("FLUXER_TOKEN", "").strip()
    if not token:
        try:
            token = TOKEN_FILE.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            raise ValueError(
                "Fluxer token is not configured. Run set-token.ps1 or set FLUXER_TOKEN."
            ) from None

    if not token or "\n" in token or "\r" in token:
        raise ValueError("Fluxer token is empty or has an invalid format.")
    return token


class FluxerApiClient:
    def __init__(
        self,
        token_provider: Callable[[], str] = read_token,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._token_provider = token_provider
        self._transport = transport

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        assert_read_only_request(method, path)
        token = self._token_provider()

        async with httpx.AsyncClient(
            timeout=20,
            follow_redirects=False,
            transport=self._transport,
        ) as client:
            discovery = await client.get(f"{ORIGIN}/.well-known/fluxer")
            if not discovery.is_success:
                raise ValueError(
                    f"Fluxer discovery returned HTTP {discovery.status_code}."
                )

            try:
                api_base = validate_api_base_url(
                    discovery.json()["endpoints"]["api_public"]
                )
            except (KeyError, TypeError):
                raise ValueError(
                    "Fluxer discovery response does not contain a valid public API URL."
                ) from None

            response = await client.request(
                method,
                f"{api_base}/v1{path}",
                headers={
                    "Authorization": token,
                    "X-Fluxer-Features": "channel_threads",
                },
                params=params,
                json=json_body,
            )

            if not response.is_success:
                message = (
                    f"Fluxer API returned HTTP {response.status_code} "
                    f"for {method} {path}."
                )
                if response.status_code == 401:
                    message += " Check the configured session or bot token."
                elif response.status_code == 403:
                    message += " The account or bot lacks access to this resource."
                elif response.status_code == 429:
                    retry_after = response.headers.get("Retry-After")
                    if retry_after:
                        message += f" Retry after {retry_after} seconds."
                raise ValueError(message)

            return response.json() if response.content else None


mcp = FastMCP("fluxer_readonly")
api = FluxerApiClient()


@mcp.tool(name="fluxer_list_guilds", annotations=READ_ONLY_ANNOTATIONS)
async def fluxer_list_guilds(limit: int = 200) -> list:
    """List Fluxer communities visible to the authenticated account (1–200)."""
    if not 1 <= limit <= 200:
        raise ValueError("Limit must be between 1 and 200.")
    return await api.request(
        "GET", "/users/@me/guilds", params={"limit": limit}
    )


@mcp.tool(name="fluxer_list_channels", annotations=READ_ONLY_ANNOTATIONS)
async def fluxer_list_channels(guild_id: str) -> list:
    """List channels visible to the authenticated account in one community."""
    gid = validate_snowflake(guild_id)
    return await api.request("GET", f"/guilds/{gid}/channels")


@mcp.tool(name="fluxer_list_dm_channels", annotations=READ_ONLY_ANNOTATIONS)
async def fluxer_list_dm_channels() -> list:
    """List open direct-message and group direct-message conversations."""
    return await api.request("GET", "/users/@me/channels")


@mcp.tool(name="fluxer_read_messages", annotations=READ_ONLY_ANNOTATIONS)
async def fluxer_read_messages(
    channel_id: str,
    limit: int = 50,
    before: str = "",
    after: str = "",
) -> list:
    """Read channel or DM history (1–100 messages), newest first by default."""
    cid = validate_snowflake(channel_id)
    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    params: dict[str, Any] = {"limit": limit}
    if before:
        params["before"] = validate_snowflake(before)
    if after:
        params["after"] = validate_snowflake(after)
    return await api.request("GET", f"/channels/{cid}/messages", params=params)


@mcp.tool(name="fluxer_get_message", annotations=READ_ONLY_ANNOTATIONS)
async def fluxer_get_message(channel_id: str, message_id: str) -> dict:
    """Read one message by channel ID and message ID."""
    cid = validate_snowflake(channel_id)
    mid = validate_snowflake(message_id)
    return await api.request("GET", f"/channels/{cid}/messages/{mid}")


@mcp.tool(name="fluxer_search_messages", annotations=READ_ONLY_ANNOTATIONS)
async def fluxer_search_messages(
    channel_id: str,
    query: str,
    limit: int = 25,
) -> dict:
    """Search indexed messages in one channel without changing Fluxer data."""
    cid = validate_snowflake(channel_id)
    query = query.strip()
    if not query or len(query) > 200:
        raise ValueError("Search query must contain 1–200 characters.")
    if not 1 <= limit <= 25:
        raise ValueError("Limit must be between 1 and 25.")

    return await api.request(
        "POST",
        "/search/messages",
        json_body={
            "channel_id": [cid],
            "context_channel_id": cid,
            "content": query,
            "hits_per_page": limit,
        },
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
