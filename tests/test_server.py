import asyncio
import unittest

import httpx

try:
    from server import (
        FluxerApiClient,
        assert_read_only_request,
        validate_api_base_url,
        validate_snowflake,
        fluxer_list_archived_threads,
        fluxer_search_threads,
    )
    IMPORT_ERROR = None
except ImportError as exc:
    IMPORT_ERROR = exc


class ServerAvailable(unittest.TestCase):
    def require_server(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")

    def test_module_exposes_read_only_guard(self):
        self.require_server()


class ReadOnlyPolicyTests(unittest.TestCase):
    def test_allows_only_documented_read_routes(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        assert_read_only_request("GET", "/users/@me/guilds")
        assert_read_only_request("GET", "/users/@me/channels")
        assert_read_only_request("GET", "/guilds/123456789/channels")
        assert_read_only_request("GET", "/channels/123456789/messages")
        assert_read_only_request("GET", "/channels/123456789/messages/987654321")
        assert_read_only_request("GET", "/channels/123456789/threads/archived/public")
        assert_read_only_request("GET", "/channels/123456789/threads/search")
        assert_read_only_request("POST", "/search/messages")

    def test_rejects_every_mutating_method(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with self.subTest(method=method):
                if method == "POST":
                    with self.assertRaises(PermissionError):
                        assert_read_only_request(method, "/channels/123456789/messages")
                else:
                    with self.assertRaises(PermissionError):
                        assert_read_only_request(method, "/users/@me/guilds")

    def test_rejects_unknown_get_routes(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        for path in (
            "/users/@me",
            "/channels/123456789",
            "/channels/not-a-number/messages",
            "/channels/123456789/messages/../messages",
        ):
            with self.subTest(path=path):
                with self.assertRaises(PermissionError):
                    assert_read_only_request("GET", path)

    def test_snowflake_requires_numeric_id(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        self.assertEqual(validate_snowflake("123456789"), "123456789")
        for value in ("", "abc", "../123", "123/456", "1 2"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_snowflake(value)

    def test_api_discovery_url_must_be_https_and_fluxer_owned(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        self.assertEqual(
            validate_api_base_url("https://fluxer.com/api"),
            "https://fluxer.com/api",
        )
        for value in (
            "http://api.fluxer.com/api",
            "https://fluxer.com.evil.example/api",
            "https://user:pass@api.fluxer.com/api",
            "https://fluxer.com/api?token=leak",
            "https://evil.example/api",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_api_base_url(value)


class ApiClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_token_is_sent_only_to_discovered_fluxer_api(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        seen = []

        def handler(request):
            seen.append(request)
            if request.url.path == "/.well-known/fluxer":
                return httpx.Response(
                    200,
                    json={"endpoints": {"api_public": "https://fluxer.com/api"}},
                )
            return httpx.Response(200, json=[{"id": "123456789"}])

        client = FluxerApiClient(
            token_provider=lambda: "flx_unit_test_secret",
            transport=httpx.MockTransport(handler),
        )
        result = await client.request("GET", "/users/@me/guilds", params={"limit": 20})

        self.assertEqual(result, [{"id": "123456789"}])
        self.assertEqual(len(seen), 2)
        self.assertNotIn("Authorization", seen[0].headers)
        self.assertEqual(seen[1].headers["Authorization"], "flx_unit_test_secret")
        self.assertEqual(seen[1].url.path, "/api/v1/users/@me/guilds")

    async def test_discovery_endpoint_is_cached_between_api_requests(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        seen = []

        def handler(request):
            seen.append(request)
            if request.url.path == "/.well-known/fluxer":
                return httpx.Response(
                    200,
                    json={"endpoints": {"api_public": "https://fluxer.com/api"}},
                )
            return httpx.Response(200, json=[])

        client = FluxerApiClient(
            token_provider=lambda: "flx_unit_test_secret",
            transport=httpx.MockTransport(handler),
        )
        await client.request("GET", "/users/@me/guilds")
        await client.request("GET", "/users/@me/channels")

        self.assertEqual(sum(r.url.path == "/.well-known/fluxer" for r in seen), 1)
        self.assertEqual(len(seen), 3)

    async def test_untrusted_discovery_host_never_receives_token(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        seen = []

        def handler(request):
            seen.append(request)
            return httpx.Response(
                200,
                json={"endpoints": {"api_public": "https://evil.example/api"}},
            )

        client = FluxerApiClient(
            token_provider=lambda: "flx_unit_test_secret",
            transport=httpx.MockTransport(handler),
        )
        with self.assertRaises(ValueError):
            await client.request("GET", "/users/@me/guilds")

        self.assertEqual(len(seen), 1)
        self.assertNotIn("Authorization", seen[0].headers)

    async def test_api_errors_do_not_disclose_token_or_response_body(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")

        def handler(request):
            if request.url.path == "/.well-known/fluxer":
                return httpx.Response(
                    200,
                    json={"endpoints": {"api_public": "https://fluxer.com/api"}},
                )
            return httpx.Response(401, text="flx_private_response_body")

        client = FluxerApiClient(
            token_provider=lambda: "flx_unit_test_secret",
            transport=httpx.MockTransport(handler),
        )
        with self.assertRaises(ValueError) as caught:
            await client.request("GET", "/users/@me/guilds")

        message = str(caught.exception)
        self.assertIn("401", message)
        self.assertNotIn("flx_unit_test_secret", message)
        self.assertNotIn("flx_private_response_body", message)

    async def test_write_request_is_rejected_before_network_access(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        called = []

        def handler(request):
            called.append(request)
            return httpx.Response(200, json={})

        client = FluxerApiClient(
            token_provider=lambda: "flx_unit_test_secret",
            transport=httpx.MockTransport(handler),
        )
        with self.assertRaises(PermissionError):
            await client.request("POST", "/channels/123456789/messages", json_body={"content": "no"})
        self.assertEqual(called, [])


if __name__ == "__main__":
    unittest.main()
class MessageNormalizationTests(unittest.TestCase):
    def test_history_is_flat_structured_and_keeps_user_relevant_fields(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        from server import normalize_message_history
        payload = [{
            "id": "900", "channel_id": "123", "guild_id": "456",
            "timestamp": "2026-12-07T10:00:00Z", "content": "The game crashes on launch",
            "author": {"id": "7", "username": "player", "global_name": "Player One"},
            "attachments": [{"id": "8", "filename": "crash.log", "size": 42, "url": "https://cdn.fluxer.com/crash.log"}],
            "embeds": [{"title": "Issue", "description": "Repro steps", "url": "https://example.com"}],
            "reactions": [{"emoji": {"name": "👍"}, "count": 2, "me": False}],
            "message_reference": {"message_id": "899", "channel_id": "123", "guild_id": "456"},
            "pinned": True, "type": 0,
        }, {"id": "899", "content": "Previous context", "author": {"username": "other"}}]
        result = normalize_message_history(payload, "123")
        self.assertEqual(result["channel_id"], "123")
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["newest_message_id"], "900")
        self.assertEqual(result["oldest_message_id"], "899")
        first = result["messages"][0]
        self.assertEqual(first["author"]["display_name"], "Player One")
        self.assertEqual(first["content"], "The game crashes on launch")
        self.assertEqual(first["attachments"][0]["filename"], "crash.log")
        self.assertEqual(first["embeds"][0]["title"], "Issue")
        self.assertEqual(first["reactions"][0]["count"], 2)
        self.assertEqual(first["reply_to"]["message_id"], "899")
        self.assertEqual(result["pagination"]["before"], "899")

    def test_empty_and_wrapped_history_responses(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        from server import normalize_message_history
        self.assertEqual(normalize_message_history([], "123")["messages"], [])
        wrapped = normalize_message_history({"messages": [{"id": "1", "content": "hi"}]}, "123")
        self.assertEqual(wrapped["count"], 1)
        self.assertEqual(wrapped["messages"][0]["content"], "hi")


class ForumThreadValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_archived_thread_timestamp_requires_timezone(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        for value in ("yesterday", "2026-12-07T10:00:00", "https://example.com"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    await fluxer_list_archived_threads("123", before=value)

    async def test_thread_search_bounds_and_sort_are_validated(self):
        if IMPORT_ERROR is not None:
            self.fail(f"Fluxer read-only server is not implemented yet: {IMPORT_ERROR}")
        with self.assertRaises(ValueError):
            await fluxer_search_threads("123", limit=26)
        with self.assertRaises(ValueError):
            await fluxer_search_threads("123", offset=10000)
        with self.assertRaises(ValueError):
            await fluxer_search_threads("123", sort_by="created_at")
