# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - 2026-12-07

### Added

- Initial local STDIO MCP server for Fluxer.
- Six read-oriented tools for communities, channels, DMs, message history, message lookup, and channel search.
- HTTP method and route allowlist.
- Fluxer API discovery and HTTPS host validation before credential use.
- Secure Windows token setup helper.
- Unit tests using \`httpx.MockTransport\`.
- English and Russian documentation.
## [Unreleased]

### Changed

- Return message history as a stable structured object with normalized authors, content, timestamps, attachment metadata, embed summaries, reactions, reply references, and pagination IDs.
- Document the message-history response shape in English and Russian.
