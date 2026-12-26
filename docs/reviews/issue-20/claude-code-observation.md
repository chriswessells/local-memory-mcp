---
id: issue-20-claude-code-restart
title: Claude Code discovery and scoped recall after restart
status: blocked
created_at: 2026-12-26T23:49:00Z
---

## Authentication preflight

Claude Code 2.1.123 on macOS ARM64 reported a saved Claude sign-in when the process had keychain access. Two independent print-mode requests from empty temporary workspaces returned HTTP 401 with `OAuth access token is invalid`. One request used the default model and one selected Haiku. Each sent a single synthetic prompt with built-in tools and slash commands disabled, an empty strict MCP configuration, and session persistence disabled.

The new disposable Claude configuration reported signed out. The account holder must authenticate that configuration before the live trial can begin. The requests captured no credentials or real memory. The server revision for the planned trial is `24e39abd174e4f8a640513352f5fa9e08f25f85a`.

## Local connection check

An unauthenticated disposable Claude configuration loaded a recorder-backed project `.mcp.json`. Running `claude mcp list` reported `local_memory` connected. The wire trace contained initialization and the initialized notification. The final entry recorded server exit 0 with no pending requests and no error. The health check did not request the tool catalog.

## Required live check

The authenticated two-process trial remains pending. It will record a client-discovered catalog, successful store check, clean first shutdown, and fresh conversation. The second client must retrieve and use the expected persisted record from the exact scope. The matching control belongs to a different exact namespace. Offline protocol checks can verify the fixture and server persistence independently.
