# Twiggy Genie — Architecture

## High-Level Flow

1. **Frontend (`web/`)** — React + Vite app providing:
   - Profile switcher & eval session minting (`POST /api/eval/token`)
   - Streaming SSE chat (`POST /api/agent/chat/stream`)
   - Live Cart panel, Order Preview confirmation card, Order Status tracker, and Tool Call Trace
2. **Backend API (`backend/`)** — FastAPI (async) backed by SQLAlchemy + Neon PostgreSQL:
   - `auth_api.py`: JWT auth and isolated `POST /api/eval/token` provisioning
   - `guardrails.py`: Code-enforced diet (`veg`, `jain`, `eggetarian`, `nonveg`), allergen blocking, open-restaurant check, and high-value (> ₹2,000) gate
   - `commerce_service.py` / `commerce_api.py`: Restaurant search, menu, cart, expiring single-use `confirmation_id` order preview, order placement, tracking, and cancellation
   - `agent_api.py`: Gemini (`gemini-3.5-flash-lite`) tool-calling loop streaming SSE events (`tool_call`, `tool_result`, `preview`, `message`, `error`, `done`)
3. **Remote MCP Server (`mcp_server/server.py`)** — Streamable HTTP MCP server mounted at `/mcp` exposing the same commerce tools.
4. **Database (Neon PostgreSQL)** — Seeded via `backend/seed.py` with 120 restaurants (`R001`–`R120`) and 3,000 dishes (`D0001`–`D3000`).
5. **Evals (`evals/run_evals.py`)** — Automated runner executing ≥25 intents from `twiggy_genie_v1/intents.json` and writing `evals/results.json`.

## Safety & Guardrails (Code-Enforced)

- **Confirmation Gate:** `place_order` requires a valid, single-use, expiring `confirmation_id` issued by `preview_order` AND explicit user confirmation (`yes` / `confirm`).
- **High-Value Gate:** Orders exceeding ₹2,000 flag `requires_high_value_confirmation` before placement.
- **Diet & Allergen Enforcement:** Applied server-side in `guardrails.py` and `commerce_service.py`, never trusted solely to the prompt.