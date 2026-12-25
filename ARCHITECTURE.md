# Twiggy Genie — Architecture

## High-Level Flow

1. **Frontend (`web/`)** — React + Vite app providing:
   - Profile switcher and evaluation-session token minting (`POST /api/eval/token`)
   - Streaming SSE chat (`POST /api/agent/chat/stream`)
   - Live Cart panel, Order Preview confirmation card, Order Status tracker, and Tool Call Trace
   - Browser-based voice input and output using Web Speech APIs, Hinglish and Telugu-English (Tenglish) prompt suggestions, and IST-aware time-of-day prompt chips for breakfast, lunch, evening snacks, and late-night suggestions

2. **Backend API (`backend/`)** — FastAPI (async), backed by SQLAlchemy and Neon PostgreSQL:
   - `auth_api.py`: JWT authentication and isolated `POST /api/eval/token` provisioning
   - `guardrails.py`: Code-enforced diet preferences (`veg`, `jain`, `eggetarian`, `nonveg`), allergen blocking, restaurant-open checks, and high-value order checks
   - `commerce_service.py` / `commerce_api.py`: Restaurant search, menu retrieval, cart operations, expiring single-use `confirmation_id` order preview, order placement, tracking, and cancellation
   - `agent_api.py`: Gemini (`gemini-3.5-flash-lite`) tool-calling loop that streams SSE events (`tool_call`, `tool_result`, `preview`, `message`, `error`, `done`)

3. **MCP Server (`mcp_server/server.py`)** — Streamable HTTP MCP server mounted in the FastAPI application at `/mcp`, exposing the commerce tools.

4. **Database (Neon PostgreSQL)** — Seeded through `backend/seed.py` with 120 restaurants (`R001`–`R120`) and 3,000 dishes (`D0001`–`D3000`).

5. **Evaluations (`evals/run_evals.py`)** — Automated runner executing 25 intents from `twiggy_genie_v1/intents.json` and writing results to `evals/results.json`.

## Architecture Diagram

```mermaid
flowchart TD
    U[User] --> WEB[React + Vite Web App]
    WEB -->|HTTP + SSE| API[FastAPI Application]
    CLIENT[MCP Client] -->|Streamable HTTP| MCP[MCP Endpoint /mcp]
    API --> AUTH[Auth & Profile API]
    API --> AGENT[Streaming Agent API]
    AGENT <--> GEM[Gemini Model]
    AGENT -->|Tool calls| SERVICE[Commerce Service]
    MCP --> TOOLS[MCP Commerce Tools]
    TOOLS --> SERVICE
    SERVICE --> GUARD[Server-side Guardrails]
    AUTH --> DB[(Neon PostgreSQL)]
    GUARD --> DB
    SERVICE --> DB
    EVAL[Evaluation Runner] -->|HTTP requests| API
```

## Safety & Guardrails (Code-Enforced)

- **Confirmation Gate:** `place_order` requires a valid, single-use, expiring `confirmation_id` issued by `preview_order`, together with explicit user confirmation (`yes` / `confirm`).
- **High-Value Check:** Orders exceeding ₹2,000 are flagged for additional confirmation during the preview flow.
- **Diet & Allergen Enforcement:** Dietary and allergen restrictions are applied server-side in `guardrails.py` and `commerce_service.py`, rather than being trusted solely to the language-model prompt.

## Main API and MCP Components

| Component | Responsibility |
|---|---|
| `backend/main.py` | Creates the FastAPI app, configures routes, and mounts the MCP endpoint. |
| `backend/auth_api.py` | Authentication, profile access, and evaluation-session token provisioning. |
| `backend/agent_api.py` | Gemini tool-calling loop and SSE response streaming. |
| `backend/guardrails.py` | Server-side dietary and allergen checks. |
| `backend/commerce_api.py` | HTTP endpoints for restaurant, menu, cart, and order workflows. |
| `backend/commerce_service.py` | Shared commerce and order logic used by the API and MCP tools. |
| `mcp_server/server.py` | MCP tools exposed over Streamable HTTP at `/mcp`. |
| `backend/seed.py` | Loads the restaurant and dish dataset into PostgreSQL. |
| `evals/run_evals.py` | Runs the automated intent evaluation suite. |

## MCP Tools

- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

## Evaluation Snapshot

The saved evaluation run contains 25 intents. The recorded results are documented in `evals/results.json`; see the README's Evaluation section for the measured metrics and test conditions.