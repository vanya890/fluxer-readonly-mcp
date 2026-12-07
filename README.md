# Fluxer Read-Only MCP

[![CI](https://github.com/vanya890/fluxer-readonly-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/vanya890/fluxer-readonly-mcp/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![Transport](https://img.shields.io/badge/MCP-stdio-6f42c1)

**A small, local Model Context Protocol server for reading Fluxer data through its HTTP API.**

[Русская документация](README.ru.md)

The server exposes eight read-oriented tools and deliberately has no message-send, edit, delete, reaction, moderation, or settings-write tools. It runs as a local STDIO process and is suitable for MCP clients such as Magpie, Claude Desktop, and other compatible hosts.

> This project is independent and is not affiliated with, endorsed by, or sponsored by Fluxer.

## Features

- List communities visible to the authenticated account.
- List channels in a community.
- List open direct-message and group direct-message conversations.
- Read channel or DM message history.
- Fetch one message by its channel and message IDs.
- Search indexed messages in one channel.
- List public archived forum threads with timestamp pagination.
- Search active or archived public forum threads with offset pagination.
- Discover the public API URL from Fluxer's `/.well-known/fluxer` document instead of constructing it locally; cache the validated URL briefly to avoid repeated discovery requests during paginated reads.
- Restrict outbound requests with an explicit HTTP method and route allowlist.
- Keep credentials outside the repository and out of process arguments.
- Run locally over STDIO without a gateway, database, WebSocket connection, or hosted service.

## Available tools

| Tool | Purpose |
| --- | --- |
| `fluxer_list_guilds` | List communities, with a configurable limit of 1–200 |
| `fluxer_list_channels` | List channels for one community |
| `fluxer_list_dm_channels` | List open DM and group-DM channels |
| `fluxer_read_messages` | Read 1–100 messages, newest first by default; supports `before` and `after` |
| `fluxer_get_message` | Read one message by channel ID and message ID |
| `fluxer_search_messages` | Search indexed messages in one channel, returning up to 25 hits |
| `fluxer_list_archived_threads` | List public archived forum posts, up to 100 per page; continue with the returned archive timestamp |
| `fluxer_search_threads` | Search active or archived public forum posts, up to 25 per page; supports offsets up to 9,975 |

The history tool returns a structured object rather than a top-level JSON array. It includes a message count, newest/oldest IDs, pagination hints, and a flat `messages` array with author, content, timestamps, attachment metadata, embed summaries, reactions, reply references, and pin state. This shape is designed to be easy for MCP clients and agents to inspect and summarize. Attachment files are not downloaded; only API-provided metadata and URLs are returned.

The server does not subscribe to live events.

## Security model

Read-only behavior is enforced in code, not just in tool descriptions:

- `GET` is allowed only for the documented community, channel, DM, message, and public forum-thread read routes.
- `POST` is allowed only for `/search/messages`, which performs a search and does not change Fluxer data.
- All other HTTP methods and routes are rejected before a network request is made.
- The API base URL is taken from Fluxer discovery and validated as HTTPS on a `fluxer.com` host before the credential is sent.
- Redirects are disabled, so an authorization header is not forwarded through an HTTP redirect.
- API error messages do not include response bodies or credentials.
- No credential is stored in this repository. `.gitignore` excludes local environments, `.env` files, token files, and common key files.

A user session token is a powerful credential. Treat it like a password. Never commit it, paste it into Issues or Pull Requests, or include it in logs.

The allowlist is intentionally narrow. When adding a read endpoint, update the allowlist and tests together. Never add write routes or weaken the policy to make an integration test pass.

## Requirements

- Python 3.10 or newer.
- [`uv`](https://docs.astral.sh/uv/) for dependency management.
- A Fluxer credential with access to the resources you intend to read.

The server accepts a Fluxer user session token as-is, or a bot token with the `Bot ` prefix. API operations can have different credential and permission requirements; consult the endpoint documentation if a particular call returns `401` or `403`. The official [Search API reference](https://docs.fluxer.com/http-api/search/) currently documents bot-token authentication for message search, so `fluxer_search_messages` may reject a user session token.

## Installation

Clone the repository and install the locked dependencies:

```powershell
git clone https://github.com/vanya890/fluxer-readonly-mcp.git
cd fluxer-readonly-mcp
uv sync --frozen
```

`uv sync` creates the local `.venv` directory, which is ignored by Git.

## Configure a token

### Windows

Run the included PowerShell helper:

```powershell
.\set-token.ps1
```

It prompts for the credential as a secure string and saves it to:

```text
%USERPROFILE%\.config\magpie\secrets\fluxer.token
```

The script restricts the file ACL to the current Windows user. It does not print the token or put it in a command-line argument.

### Other operating systems or custom paths

Set `FLUXER_TOKEN_FILE` to a file containing the credential:

```bash
export FLUXER_TOKEN_FILE="$HOME/.config/fluxer/fluxer.token"
```

Alternatively, set `FLUXER_TOKEN` in the process environment. A token file is preferable because environment variables may be visible to other processes running under the same account.

The credential is read when a tool is called, not when the MCP server starts.

## Run locally

```powershell
uv run python server.py
```

The process speaks MCP over STDIO. Do not start it as a public network service or share its STDIO stream with unrelated programs.

## Configure an MCP client

Use the following as a template and replace the paths for your machine:

```json
{
  "mcpServers": {
    "fluxer-readonly": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "C:\\\\path\\\\to\\\\fluxer-readonly-mcp",
        "python",
        "server.py"
      ],
      "env": {
        "FLUXER_TOKEN_FILE": "C:\\\\Users\\\\YOUR_USER\\\\.config\\\\magpie\\\\secrets\\\\fluxer.token"
      }
    }
  }
}
```

For Magpie, the same server can be registered as a local STDIO MCP. Run the following from PowerShell after `uv sync`:

```powershell
magpie library mcp add fluxer-readonly "$PWD\.venv\Scripts\python.exe" agents=claude,codex --local -- "$PWD\server.py"
```

If the name is already registered, update the existing Magpie entry rather than creating a second server with a different name.

## Tests

The test suite uses `httpx.MockTransport`; it does not need a real Fluxer token and does not contact Fluxer:

```powershell
uv run --frozen python -m py_compile server.py
uv run --frozen python -m unittest discover -s tests -v
```

The GitHub Actions workflow runs the same syntax check and unit tests across the supported Python versions.

## Project layout

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
├── examples/
│   └── mcp-client-config.json
├── tests/
│   └── test_server.py
├── .gitignore
├── AGENTS.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── README.md
├── README.ru.md
├── SECURITY.md
├── pyproject.toml
├── server.py
├── set-token.ps1
└── uv.lock
```

## API references

- [Fluxer API documentation](https://docs.fluxer.com/http-api/)
- [Fluxer endpoint discovery](https://docs.fluxer.com/http-api/instance/)
- [Fluxer authentication](https://docs.fluxer.com/authentication/)
- [Fluxer message search](https://docs.fluxer.com/http-api/search/)
- [Fluxer threads and forum endpoints](https://docs.fluxer.com/http-api/threads/)
- [Model Context Protocol](https://modelcontextprotocol.io/)

## License

No license has been assigned to this repository yet. Until a `LICENSE` file is added, do not assume that the code is licensed for redistribution or reuse.

## Trademark

Fluxer is a trademark of its respective owner. This project is an independent compatibility integration and does not imply affiliation with Fluxer.
