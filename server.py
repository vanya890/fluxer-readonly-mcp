from __future__ import annotations

import os
import re
import time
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
    re.compile(r"^/channels/[0-9]{1,25}/threads/archived/public$"),
    re.compile(r"^/channels/[0-9]{1,25}/threads/search$"),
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
        self._api_base: str | None = None
        self._api_base_expires_at = 0.0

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
            if self._api_base and time.monotonic() < self._api_base_expires_at:
                api_base = self._api_base
            else:
                discovery = await client.get(f"{ORIGIN}/.well-known/fluxer")
                if discovery.status_code == 429 and self._api_base:
                    # Discovery is stable; reuse the last validated endpoint during throttling.
                    api_base = self._api_base
                elif not discovery.is_success:
                    raise ValueError(
                        f"Fluxer discovery returned HTTP {discovery.status_code}."
                    )
                else:
                    try:
                        api_base = validate_api_base_url(
                            discovery.json()["endpoints"]["api_public"]
                        )
                    except (KeyError, TypeError):
                        raise ValueError(
                            "Fluxer discovery response does not contain a valid public API URL."
                        ) from None
                    self._api_base = api_base
                self._api_base_expires_at = time.monotonic() + 300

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


def _message_author(author: Any) -> dict[str, Any] | None:
    if not isinstance(author, dict):
        return None
    return {
        "id": author.get("id"), "username": author.get("username"),
        "global_name": author.get("global_name"),
        "display_name": author.get("global_name") or author.get("username"),
        "bot": author.get("bot", False),
    }


def _normalize_message(message: Any) -> dict[str, Any]:
    """Keep useful message fields while avoiding deeply nested API payloads."""
    if not isinstance(message, dict):
        return {"content": str(message)}
    attachments = []
    for item in message.get("attachments") or []:
        if isinstance(item, dict):
            attachments.append({
                "id": item.get("id"), "filename": item.get("filename"),
                "content_type": item.get("content_type"), "size": item.get("size"),
                "url": item.get("url"), "width": item.get("width"),
                "height": item.get("height"),
            })
    embeds = []
    for item in message.get("embeds") or []:
        if isinstance(item, dict):
            embeds.append({
                "title": item.get("title"), "description": item.get("description"),
                "url": item.get("url"), "type": item.get("type"),
            })
    reactions = []
    for item in message.get("reactions") or []:
        if isinstance(item, dict):
            emoji = item.get("emoji") or {}
            reactions.append({
                "emoji": emoji.get("name") if isinstance(emoji, dict) else str(emoji),
                "count": item.get("count", 0), "me": item.get("me", False),
            })
    reference = message.get("message_reference")
    if isinstance(reference, dict):
        reference = {
            "message_id": reference.get("message_id"),
            "channel_id": reference.get("channel_id"),
            "guild_id": reference.get("guild_id"),
        }
    else:
        reference = None
    return {
        "id": message.get("id"), "channel_id": message.get("channel_id"),
        "guild_id": message.get("guild_id"), "timestamp": message.get("timestamp"),
        "edited_timestamp": message.get("edited_timestamp"),
        "author": _message_author(message.get("author")),
        "content": message.get("content") or "", "attachments": attachments,
        "embeds": embeds, "reactions": reactions, "reply_to": reference,
        "pinned": message.get("pinned", False), "type": message.get("type"),
    }


def normalize_message_history(payload: Any, channel_id: str) -> dict[str, Any]:
    """Return a stable object shape instead of an opaque top-level JSON array."""
    if isinstance(payload, list):
        raw_messages = payload
    elif isinstance(payload, dict):
        raw_messages = payload.get("messages")
        if not isinstance(raw_messages, list):
            raw_messages = payload.get("results")
        if not isinstance(raw_messages, list):
            raw_messages = []
    else:
        raw_messages = []
    messages = [_normalize_message(item) for item in raw_messages]
    oldest = messages[-1].get("id") if messages else None
    newest = messages[0].get("id") if messages else None
    return {
        "channel_id": channel_id, "count": len(messages), "messages": messages,
        "oldest_message_id": oldest, "newest_message_id": newest,
        "pagination": {
            "before": oldest, "after": newest,
            "note": "Messages are returned newest first. Use before=oldest_message_id to load older history.",
        },
    }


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
) -> dict:
    """Read history as structured messages with author, content, timestamps, attachments and pagination."""
    cid = validate_snowflake(channel_id)
    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    params: dict[str, Any] = {"limit": limit}
    if before:
        params["before"] = validate_snowflake(before)
    if after:
        params["after"] = validate_snowflake(after)
    payload = await api.request("GET", f"/channels/{cid}/messages", params=params)
    return normalize_message_history(payload, cid)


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


@mcp.tool(name="fluxer_list_archived_threads", annotations=READ_ONLY_ANNOTATIONS)
async def fluxer_list_archived_threads(
    channel_id: str,
    limit: int = 100,
    before: str = "",
) -> dict:
    """List public archived forum threads, newest archived first, with timestamp pagination."""
    cid = validate_snowflake(channel_id)
    if not 2 <= limit <= 100:
        raise ValueError("Limit must be between 2 and 100.")
    params: dict[str, Any] = {"limit": limit}
    if before:
        if len(before) > 64 or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})",
            before,
        ):
            raise ValueError("Before must be an ISO 8601 timestamp with a timezone.")
        params["before"] = before
    return await api.request(
        "GET", f"/channels/{cid}/threads/archived/public", params=params
    )


@mcp.tool(name="fluxer_search_threads", annotations=READ_ONLY_ANNOTATIONS)
async def fluxer_search_threads(
    channel_id: str,
    name: str = "",
    archived: bool | None = None,
    sort_by: str = "last_message_time",
    sort_order: str = "desc",
    limit: int = 25,
    offset: int = 0,
) -> dict:
    """Search active or archived public forum threads; supports offset pagination."""
    cid = validate_snowflake(channel_id)
    query = name.strip()
    if len(query) > 100:
        raise ValueError("Thread name query must not exceed 100 characters.")
    if sort_by not in {"last_message_time", "archive_time", "relevance", "creation_time"}:
        raise ValueError("Unsupported thread sort field.")
    if sort_order not in {"asc", "desc"}:
        raise ValueError("Sort order must be asc or desc.")
    if not 1 <= limit <= 25:
        raise ValueError("Limit must be between 1 and 25.")
    if not 0 <= offset <= 9975:
        raise ValueError("Offset must be between 0 and 9975.")
    params: dict[str, Any] = {
        "sort_by": sort_by, "sort_order": sort_order,
        "limit": limit, "offset": offset,
    }
    if query:
        params["name"] = query
    if archived is not None:
        params["archived"] = str(archived).lower()
    return await api.request(
        "GET", f"/channels/{cid}/threads/search", params=params
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
