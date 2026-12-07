# Contributing

Thank you for considering a contribution.

## Scope

This server exists to expose a deliberately small, read-only subset of the Fluxer HTTP API. Contributions must preserve that boundary.

Good contributions include:

- Fixing a read-only API integration bug.
- Improving validation, error handling, or credential safety.
- Adding a documented read endpoint with an explicit allowlist rule and tests.
- Improving installation, compatibility, or documentation.

Out of scope:

- Sending, editing, or deleting messages.
- Reactions, moderation, channel/server administration, or settings changes.
- Gateway listeners, voice, video, or background account automation.
- Adding a broad generic HTTP proxy or arbitrary URL support.

## Development setup

\`\`\`powershell
uv sync --frozen
uv run --frozen python -m py_compile server.py
uv run --frozen python -m unittest discover -s tests -v
\`\`\`

Tests must use fake credentials and \`httpx.MockTransport\`. Do not use a real Fluxer account or token in CI.

## Pull requests

- Keep each PR focused.
- Explain the behavior change and the reason for it.
- Include tests for success, validation failure, and security boundaries where relevant.
- Update both English and Russian documentation when user-visible behavior changes.
- Confirm that \`git diff --check\` passes.
- Never include tokens, cookies, private message content, screenshots of private conversations, or local configuration files.

## Read-only review checklist

- [ ] Every new request path is validated before network access.
- [ ] No write route has been added.
- [ ] The search POST exception remains limited to the exact search endpoint.
- [ ] The token is sent only after validating the discovered HTTPS API host.
- [ ] Redirects remain disabled.
- [ ] Tests use fake data and do not contact Fluxer.
