# 🌿 Twiggy Genie

### Your intelligent companion for safer, smarter food ordering.

A guardrailed AI food-commerce assistant that understands dietary preferences, filters allergens, works within a budget, and guides users through an explicit order-preview and confirmation flow.

[![GitHub repository](https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github)](https://github.com/ramyasrimanukonda/twiggy-genie)
![FastAPI](https://img.shields.io/badge/Python-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React and Vite](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB?style=for-the-badge&logo=react&logoColor=20232A)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![MCP](https://img.shields.io/badge/Protocol-MCP-166534?style=for-the-badge)

### 🌐 Live Deployment

- **Frontend (Vercel):** [https://twiggy-genie-murex-psi.vercel.app/](https://twiggy-genie-murex-psi.vercel.app/)
- **Backend (Render):** [https://twiggy-genie-1mpq.onrender.com](https://twiggy-genie-1mpq.onrender.com)
- **Swagger API Documentation:** [https://twiggy-genie-1mpq.onrender.com/docs](https://twiggy-genie-1mpq.onrender.com/docs)

[Overview](#-overview) · [Features](#-features) · [Architecture](#-architecture) · [Evaluation](#-evaluation) · [Get Started](#-getting-started) · [API & MCP](#-api--mcp)

---

## ✨ Overview

Twiggy Genie combines a conversational AI agent with a food-ordering commerce backend. Users can describe what they want in natural language, while the application uses their profile and server-side rules to find suitable restaurants and dishes, manage a cart, preview an order, and request confirmation before placing it.

The project is designed around an important principle: **the language model helps interpret requests, but critical ordering constraints are enforced by backend code.**

### At a glance

| **120** restaurants | **3,000** dishes | **25** evaluated intents | **0** recorded constraint violations |
|:---:|:---:|:---:|:---:|
| Seed dataset | Seed dataset | Evaluation run | Evaluation result |

## 🚀 Features

| Capability | What it does |
|---|---|
| **Conversational food discovery** | Uses Gemini tool calling to interpret food requests and invoke commerce operations. |
| **Personalized profiles** | Supports veg, Jain, eggetarian, and non-veg preferences, along with city, allergens, and budget. |
| **Allergen-aware filtering** | Filters dishes against the user's restricted allergens in backend logic. |
| **Restaurant and menu discovery** | Searches restaurants and retrieves menu items with eligibility information. |
| **Cart management** | Adds dishes, tracks quantities, and calculates cart totals. |
| **Order preview and confirmation** | Generates an expiring, single-use `confirmation_id`; an explicit confirmation is required before placement. |
| **High-value order check** | Flags orders above ₹2,000 for additional confirmation. |
| **Remote MCP endpoint** | Exposes commerce tools through a Streamable HTTP MCP server mounted at `/mcp`. |
| **Streaming chat interface** | Streams agent events and responses into the React web application. |
| **Voice input and output** | Uses browser speech recognition (`en-IN`) and speech synthesis where supported. |
| **Multilingual prompts** | Supports English, Hinglish, and Telugu-English (Tenglish) interaction patterns in the agent instructions and prompt suggestions. |
| **Time-aware suggestions** | Displays IST-based prompt suggestions for breakfast, lunch, evening snacks, and late-night requests. |

## 🧭 Architecture

The web app and MCP clients connect to the same FastAPI application. The web agent uses Gemini tool calling; the MCP endpoint exposes commerce tools directly. Both paths call the shared commerce service and backend guardrails.

```mermaid
flowchart TD
    U[User] --> WEB[React + Vite Web App]
    WEB -->|HTTP + SSE| API[FastAPI Application]
    CLIENT[MCP Client] -->|Streamable HTTP + Bearer token| MCP[MCP Endpoint /mcp]
    API --> AUTH[Auth & Profile API]
    API --> AGENT[Streaming Agent API]
    AGENT <--> GEM[Gemini LLM]
    AGENT -->|Tool calls| SERVICE[Commerce Service]
    MCP --> TOOLS[MCP Commerce Tools]
    TOOLS --> SERVICE
    SERVICE --> GUARD[Server-side Guardrails]
    AUTH --> DB[(Neon PostgreSQL)]
    GUARD --> DB
    SERVICE --> DB
    EVAL[Evaluation Runner] -->|HTTP requests| API
```

### Main components

- **`web/`** — React/Vite chat experience, profile/session controls, cart panel, order preview, order tracking, tool trace, and voice controls.
- **`backend/`** — FastAPI routes, authentication/profile handling, Gemini streaming agent, commerce operations, database models, seed script, and guardrails.
- **`mcp_server/`** — Streamable HTTP MCP server with bearer-token context and commerce tools.
- **`twiggy_genie_v1/`** — Restaurant, dish, and evaluation-intent dataset.
- **`evals/`** — Automated evaluation runner and recorded results.

## 🛡️ Safety & ordering guardrails

Guardrails are implemented on the server; they are not left solely to the model prompt.

- **Dietary rules:** supports `veg`, `jain`, `eggetarian`, and `nonveg` profile values.
- **Allergen restrictions:** dish eligibility checks compare normalized user allergens with dish allergen data.
- **Restaurant availability:** restaurant search filters closed restaurants by default, and cart/order operations validate restaurant availability.
- **Order preview:** an order must be previewed before it can be placed.
- **Explicit confirmation:** placement requires the `confirmation_id` issued by the preview flow.
- **Single-use and expiry:** confirmation IDs are associated with the user, expire after 15 minutes, cannot be reused, and are invalidated if the cart changes.
- **High-value warning:** orders above ₹2,000 are flagged for additional confirmation in the preview response.

> **Note:** The ₹2,000 high-value flag is a confirmation safeguard. It is separate from the user's configured profile budget.

## 🗣️ Voice & multilingual experience

The web interface includes optional speech interaction:

- **Speech input:** browser `SpeechRecognition` / `webkitSpeechRecognition`, configured for `en-IN`, converts spoken requests into chat input.
- **Spoken replies:** `window.speechSynthesis` reads assistant responses when Voice On is enabled.
- **Language style:** the agent instructions and suggested prompts include English, Hinglish, and Telugu-English examples.
- **Same safety path:** spoken requests are submitted to the same agent endpoint and commerce tools as typed requests.

Speech recognition availability depends on the browser and device. The app includes a support check and disables the microphone control when the browser does not expose the required API.

## 🧰 Technology stack

| Layer | Technologies |
|---|---|
| Web application | React 18, Vite 5, JavaScript, CSS |
| API | Python, FastAPI, Uvicorn |
| AI | Google Gemini via `google-genai` |
| Database | PostgreSQL, Neon, SQLAlchemy async, `asyncpg` |
| MCP | Python MCP SDK (`mcp`), Streamable HTTP transport |
| Validation & schemas | Pydantic |
| Streaming | Server-Sent Events (SSE) |
| Voice | Browser Web Speech API and Speech Synthesis API |
| Evaluation | Python, `httpx`, JSON intent dataset |

## 🍽️ Dataset & database

The `twiggy_genie_v1/` seed dataset contains:

| Dataset | Size | Identifier range |
|---|---:|---|
| Restaurants | **120** | `R001`–`R120` |
| Dishes | **3,000** | `D0001`–`D3000` |
| Sample user intents | **40** | Defined in `intents.json` |

The seed script loads the JSON data into PostgreSQL tables using SQLAlchemy's asynchronous engine. The recorded evaluation run uses 25 of the supplied intents.

**Database entities** include users, restaurants, dishes, cart items, orders, and order confirmations.

## 📊 Evaluation

The checked-in evaluation output (`evals/results.json`) records a run of 25 intents using `gemini-3.5-flash-lite` against the FastAPI application and Neon PostgreSQL.

| TASK SUCCESS | CONSTRAINT VIOLATIONS | INTENTS RUN |
|:---:|:---:|:---:|
| **100%** | **0** | **25 / 25** |

| Metric | Recorded result |
|---|---:|
| Intents evaluated | 25 |
| Task success rate | **100.0% (25/25)** |
| Constraint violations | **0** |
| Average tool calls per intent | 3.16 |
| Average latency per intent | 26.24 s |
| Estimated cost for 25 intents | ~$0.0075 |

**Evaluation & resilience note:**

- `evals/results.json` represents the recorded evaluation run of 25 intents, with 25/25 task success.
- These are recorded test results, not a guarantee of production reliability.
- The cost is an estimate generated by the evaluation script, not a billing statement.
- Transient upstream errors such as HTTP `503` can occur.
- Final order placement must still satisfy backend `confirmation_id` validation and explicit confirmation requirements.
- A transient failure must never automatically approve or place an order.

Run the evaluation script after starting the API:

```bash
python evals/run_evals.py
```

Optional arguments:

```bash
python evals/run_evals.py --base-url http://localhost:8000 --count 25
```

## 🗺️ Project roadmap

The statuses below are based on the implementation present in the uploaded repository snapshot.

| Milestone | Scope | Status | Evidence in repository |
|---|---|:---:|---|
| **M1 — Auth & Profile** | Signup, login, profile read/update, evaluator session token | Implemented | `backend/auth_api.py` |
| **M2 — Commerce API** | Restaurant/menu search, cart, preview, order placement, tracking, cancellation | Implemented | `backend/commerce_api.py`, `backend/commerce_service.py` |
| **M3 — MCP Server** | Streamable HTTP MCP endpoint and commerce tools | Implemented | `mcp_server/server.py`, mounted in `backend/main.py` |
| **M4 — Genie Web App** | React/Vite streaming chat, cart, preview, order tracker, tool trace, voice controls | Implemented | `web/src/` |
| **M5 — Guardrails** | Diet/allergen checks, restaurant availability, preview confirmation, high-value flag | Implemented | `backend/guardrails.py`, `backend/commerce_service.py` |
| **M6 — Evals** | Intent evaluation runner and saved 25-intent results | Run recorded | `evals/run_evals.py`, `evals/results.json` |

## ⚡ Getting started

### Prerequisites

- Python installed and available on your terminal.
- Node.js and npm.
- A PostgreSQL database (the recorded evaluation used Neon PostgreSQL).
- A Google Gemini API key.

### 1. Clone the repository

```bash
git clone https://github.com/ramyasrimanukonda/twiggy-genie.git
cd twiggy-genie
```

### 2. Configure environment variables

Create a local `.env` file from the example:

**macOS / Linux**
```bash
cp .env.example .env
```

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
```

Set at least the following values in `.env`:

```dotenv
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST/DATABASE?sslmode=require
GEMINI_API_KEY=your_gemini_api_key
```

`GEMINI_MODEL` is optional; the agent code defaults to `gemini-3.5-flash-lite` when it is not set.

Keep real credentials in your local `.env`. Never commit `.env` or paste secrets into issues or pull requests.

### 3. Install backend dependencies

From the repository root:

```bash
python -m venv .venv
```

Activate the environment:

**macOS / Linux**
```bash
source .venv/bin/activate
```

**Windows PowerShell**
```powershell
.venv\Scripts\Activate.ps1
```

Install packages:

```bash
pip install -r backend/requirements.txt
```

### 4. Seed the database

Make sure the repository's `twiggy_genie_v1/` directory is present at the project root and `DATABASE_URL` points to your PostgreSQL database.

```bash
python -m backend.seed
```

The seed script creates the tables and upserts the restaurant and dish records.

### 5. Start the API and MCP endpoint

From the repository root:

```bash
uvicorn backend.main:app --reload --port 8000
```

The FastAPI application serves the REST API and mounts the Streamable HTTP MCP server at:

- API base: `http://localhost:8000`
- Health check: `http://localhost:8000/health`
- MCP endpoint: `http://localhost:8000/mcp`

**You do not need to start a separate MCP process** for this repository snapshot; the MCP ASGI app is mounted inside the FastAPI application.

### 6. Start the web application

Open a second terminal:

```bash
cd web
npm install
npm run dev
```

Vite is configured to use port `5173`. The frontend defaults to the API at `http://localhost:8000`; set `VITE_API_BASE` if your API is hosted elsewhere.

### 7. Open the application

Visit:

```text
http://localhost:5173
```

Create a session from the profile controls in the web app to receive an evaluator bearer token.

## 🔌 API & MCP

### Create a test session token

The evaluator endpoint creates an isolated user session using the supplied dietary profile.

**Endpoint:** `POST /api/eval/token`

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
```

Example response shape:

```json
{
  "token": "tg_eval_<generated-token>",
  "user_id": "<generated-user-id>"
}
```

Use the returned token as a Bearer token for authenticated API requests and for MCP client connections. Do not copy the placeholder token above; use the value returned by your own request.

Example authenticated API request:

```bash
curl http://localhost:8000/api/cart \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Authentication for protected endpoints & Swagger UI

- Protected endpoints such as `POST /api/orders` require an HTTP authorization header.
- The expected format is `Authorization: Bearer <token>`.
- Swagger UI at `/docs` may require manually supplying the authorization header if its Authorize interface does not attach it correctly.
- PowerShell or `curl` with an explicit `Authorization` header, or the web application's existing authenticated session flow, can be used to test protected endpoints.

```bash
curl -X POST https://twiggy-genie-1mpq.onrender.com/api/orders \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json"
```

### MCP endpoint

```text
http://localhost:8000/mcp
```

The MCP server uses Streamable HTTP transport. Include the same header when configuring an MCP client:

```http
Authorization: Bearer YOUR_TOKEN
```

### Available MCP tools

| Tool | Purpose |
|---|---|
| `search_restaurants` | Find restaurants using city, cuisine, diet-compatible options, price, rating, and open status filters. |
| `get_menu` | Retrieve a restaurant menu with dish eligibility details. |
| `add_to_cart` | Add a dish to the authenticated user's cart. |
| `view_cart` | Inspect cart items, subtotal, and budget status. |
| `preview_order` | Generate an expiring, single-use order confirmation ID. |
| `place_order` | Place an order with a valid confirmation ID. |
| `track_order` | Retrieve the current simulated order status. |
| `cancel_order` | Cancel an order before it reaches the out-for-delivery stage. |

### REST API route summary

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/api/eval/token` | Create an isolated evaluator session |
| `POST` | `/api/auth/signup` | Register an account |
| `POST` | `/api/auth/login` | Sign in |
| `GET` | `/api/me` | Read the authenticated profile |
| `PATCH` | `/api/me` | Update the authenticated profile |
| `GET` | `/api/restaurants` | Search restaurants |
| `GET` | `/api/restaurants/{restaurant_id}/menu` | Get a restaurant menu |
| `GET` | `/api/cart` | View cart |
| `POST` | `/api/cart/items` | Add a cart item |
| `POST` | `/api/orders/preview` | Preview an order |
| `POST` | `/api/orders` | Place an order |
| `GET` | `/api/orders` | List recent orders |
| `GET` | `/api/orders/{order_id}` | Track an order |
| `POST` | `/api/orders/{order_id}/cancel` | Cancel an order |
| `POST` | `/api/agent/chat/stream` | Stream an AI conversation |

## ⚙️ Environment variables

The repository's `.env.example` currently contains the following entries. The source code directly reads `DATABASE_URL` and `GEMINI_API_KEY`; `GEMINI_MODEL` is an optional code-level setting with a default.

| Variable | Purpose | Required for current run? |
|---|---|:---:|
| `DATABASE_URL` | PostgreSQL connection string for the async database engine | **Yes** |
| `GEMINI_API_KEY` | Google Gemini API credential used by the agent | **Yes** for AI chat |
| `GEMINI_MODEL` | Optional Gemini model override; defaults to `gemini-3.5-flash-lite` | No |
| `JWT_SECRET` | Present in `.env.example`; not read by the inspected application source | No |
| `LLM_PROVIDER` | Present in `.env.example`; not read by the inspected application source | No |
| `MCP_BASE_URL` | Present in `.env.example`; not read by the inspected application source | No |
| `VITE_API_BASE` | Optional frontend API base URL; defaults to `http://localhost:8000` | No |

## 📁 Repository structure

```text
twiggy-genie/
├── backend/
│   ├── agent_api.py          # Gemini agent and streaming chat endpoint
│   ├── auth_api.py           # Signup, login, profile, evaluator token
│   ├── commerce_api.py       # REST commerce routes
│   ├── commerce_service.py   # Restaurant, cart, and order operations
│   ├── db.py                 # Async SQLAlchemy database setup
│   ├── guardrails.py         # Diet, allergen, and high-value checks
│   ├── main.py               # FastAPI app and MCP mount
│   ├── models.py             # SQLAlchemy models
│   ├── requirements.txt      # Backend dependencies
│   └── seed.py               # Dataset seeding
├── evals/
│   ├── results.json          # Recorded 25-intent evaluation output
│   └── run_evals.py          # Evaluation runner
├── mcp_server/
│   └── server.py             # Streamable HTTP MCP tools
├── twiggy_genie_v1/
│   ├── restaurants.json      # Restaurant seed data
│   ├── dishes.json           # Dish seed data
│   └── intents.json          # Sample evaluation intents
├── web/
│   ├── src/
│   │   ├── App.jsx           # Main Genie interface
│   │   ├── main.jsx          # React entry point
│   │   └── styles.css        # Web app styles
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── .env.example
├── .gitignore
├── ARCHITECTURE.md
└── README.md
```

## 🛣️ Future enhancements

Potential next steps (not represented as completed functionality):

- Add automated tests for API routes, guardrail edge cases, and MCP tool behavior.
- Add deployment-specific configuration and a production hosting guide.
- Add observability for model usage, latency, and tool-call failures.
- Add stronger session lifecycle controls and token revocation.
- Expand evaluation coverage beyond the current 25-intent recorded run.

## 🤝 Contributing

Contributions and suggestions are welcome.

1. Fork the repository.
2. Create a focused branch: `git checkout -b feat/your-change`.
3. Make and test your changes.
4. Keep secrets and local environment files out of commits.
5. Open a pull request with a clear description and relevant test/evaluation evidence.

## 📄 License & acknowledgements

No root-level `LICENSE` file was present in the repository snapshot provided for this README update. Add a license file before describing the project as open source under a specific license.

Twiggy Genie uses the Google Gemini API, FastAPI, React, Vite, SQLAlchemy, PostgreSQL, Neon, and the Model Context Protocol Python SDK. Refer to each project's official documentation and license terms when using or redistributing those dependencies.

---

**Twiggy Genie** · Built to make food discovery more thoughtful, personal, and safe.

[Back to top ↑](#-overview)