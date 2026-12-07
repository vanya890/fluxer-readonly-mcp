# Security policy

## Supported versions

Security fixes are currently intended for the latest repository state on the default branch. There are no separately maintained release branches yet.

## Reporting a vulnerability

Please use GitHub's **Report a vulnerability** flow for this repository so a report can be sent privately.

Do not publish credentials, session tokens, cookies, private messages, or an exploit that exposes another person's data in a public Issue or Pull Request.

## Credential handling

A Fluxer session token can act as the account owner. Keep it out of source control, process arguments, logs, screenshots, Issues, and Pull Requests. Store it in a user-restricted file or a dedicated secret manager.

## Security design

The implementation uses a narrow HTTP method/path allowlist, validates the discovered API host before sending credentials, disables redirects, and avoids returning API response bodies in error messages. These controls are defense in depth; they do not make a compromised host, operating system, or MCP client trustworthy.
