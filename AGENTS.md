# Agent instructions

## Project purpose

Maintain a small local MCP server for reading Fluxer data. The project is deliberately read-only.

## Non-negotiable safety boundaries

- Never add tools that send, edit, delete, pin, react to, moderate, or otherwise mutate Fluxer data.
- The only permitted HTTP methods are the exact routes in \`server.py\`: allowlisted \`GET\` routes plus \`POST /search/messages\`.
- Search is read-only despite using HTTP POST. Do not treat this as permission to add other POST routes.
- Keep API URL discovery and host validation before sending Authorization credentials.
- Keep redirects disabled.
- Never put real tokens, cookies, passwords, private messages, or personal account data in source, tests, fixtures, logs, Issues, PRs, or commits.
- Do not use a real user token in automated tests. Use \`httpx.MockTransport\` and fake credentials only.
- Do not weaken tests or route validation to make a failing request appear successful.

## Development workflow

1. Read \`README.md\` and the relevant code/tests before changing behavior.
2. Keep changes focused and preserve the minimal dependency footprint.
3. For every new read route, add explicit allowlist coverage and a test.
4. Run:
   - \`uv run --frozen python -m py_compile server.py\`
   - \`uv run --frozen python -m unittest discover -s tests -v\`
5. Inspect \`git diff --check\` and \`git status --short\` before committing.
6. Never commit \`.venv\`, tokens, environment files, private user data, or test output containing credentials.

## Project conventions

- Python 3.10+.
- Keep the server local and STDIO-based.
- Use the Fluxer discovery document for the public API base URL.
- Keep user-facing documentation in English and Russian.
