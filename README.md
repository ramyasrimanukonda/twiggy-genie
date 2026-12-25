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

## Evaluation Results (M6 — `evals/run_evals.py`)

Evaluated against 25 intents from `twiggy_genie_v1/intents.json` using `gemini-3.5-flash-lite` over live FastAPI + Neon PostgreSQL.

| Metric | Value |
| :--- | :--- |
| Intents Run | 25 |
| Task Success Rate | **100.0%** (25 / 25) |
| Constraint Violations | **0** |
| Avg Tool Calls / Intent | 3.16 |
| Avg Latency / Intent | 26.24 s |
| Estimated Cost (25 intents) | ~$0.0075 |

# Twiggy Genie

Guardrailed food-ordering commerce API, remote Streamable HTTP MCP server (`/mcp`), and streaming React/Vite agent (`web/`) backed by FastAPI, SQLAlchemy async, and Neon PostgreSQL.

## Dataset & Seed
- Seeded from `twiggy_genie_v1`: **120 restaurants** (`R001`–`R120`) and **3,000 dishes** (`D0001`–`D3000`).
- Server-side `guardrails.py` enforces diet (`veg`, `jain`, `eggetarian`, `nonveg`), allergen blocking, open-restaurant status, and high-value (> ₹2,000) re-confirmation.

## How to Get a Test Token (Evaluator Contract)
Provision an isolated user session and bearer token via `POST /api/eval/token`:

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'

  ## Bonus Features

### Voice Ordering (Speech In & Out)
- **Speech-to-Text (Mic Input):** Uses the browser Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`, configured for `en-IN`) so users can speak orders directly into the chat composer.
- **Text-to-Speech (Spoken Replies):** Uses `window.speechSynthesis` with a **Voice On / Voice Off** toggle so assistant responses are read aloud automatically after streaming completes.
- **Safety:** Voice-transcribed requests flow through the exact same MCP guardrails, cart validation, and single-use `confirmation_id` preview flow as typed prompts.

## Bonus Features

- **Voice Ordering (Speech In & Out):** Browser Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition` for `en-IN` mic input + `window.speechSynthesis` with a **Voice On / Voice Off** toggle).
- **Hinglish & Tenglish (Telhinglish) Support:** System prompt and quick-prompt chips support casual Hindi-English and Telugu-English requests (e.g., `"Bhai spicy veg under ₹300, jaldi bhejo"` / `"Lunch ki manchi veg meal chupinchu under ₹350"`) while preserving strict `preview_order` and `confirmation_id` guardrails.
- **Time-of-Day Smart Suggestions:** Dynamic IST-aware context badge and prompt chips adapt automatically between Morning Breakfast, Lunch Specials, Evening Snacks, and Late-Night Cravings.