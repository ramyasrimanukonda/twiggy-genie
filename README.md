# Twiggy Genie

## Setup
1. Copy .env.example to .env and add Postgres and LLM keys.
2. Extract twiggy_genie_v1.zip into twiggy_genie_v1/.
3. Install dependencies and run DB seed, API, and MCP server.

## Test Token and MCP Auth
POST /api/eval/token with diet, allergens, city, and budget; use the returned token as Bearer on /mcp.

## Feature Status
- M1 Auth and Profile: pending
- M2 Commerce API: pending
- M3 MCP Server: pending
- M4 Genie Web App: pending
- M5 Guardrails: pending
- M6 Evals: pending

## AI Usage Log
- Initial scaffold created on 2026-12-22.
