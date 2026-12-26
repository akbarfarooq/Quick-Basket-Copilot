<div align="center">

# QuickBasket Copilot

AI-powered customer and staff support copilot for QuickBasket, built with LangChain, FastAPI, Gemini, and Pinecone.

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1.x-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Pinecone](https://img.shields.io/badge/Pinecone-000000?style=for-the-badge&logo=pinecone&logoColor=white)
[![GitHub Stars](https://img.shields.io/github/stars/akbarfarooq/Quick-Basket-Copilot?style=for-the-badge)](https://github.com/akbarfarooq/Quick-Basket-Copilot/stargazers)

</div>

## Overview

QuickBasket Copilot is an AI support platform for QuickBasket, an online grocery and home store in Karachi. It combines an authenticated customer web assistant with a terminal-based staff copilot and ticket desk. Help-center answers are grounded in Pinecone vector search, while order lookups, refund eligibility, and payout calculations are enforced deterministically in plain Python with human-in-the-loop approvals and layered security guardrails.

## Key Capabilities

- **Customer Web Assistant** — Authenticated web chat (`web/` and `copilot/api.py`) where customers check orders, browse products, ask help-center questions with source citations, request refunds, and track support tickets.
- **Staff CLI & Ticket Desk** — Interactive terminal copilot (`copilot/cli.py`) with human-in-the-loop refund approval, plus ticket commands to list, inspect, reply, update status, and approve or reject refunds.
- **Help Center Retrieval (RAG)** — Markdown articles in `data/help/` are split by heading, embedded with Google Generative AI embeddings, and indexed in Pinecone (`copilot/knowledge.py`) for grounded, traceable answers.
- **Automated Ticket Triage** — Structured classification assigns category, priority, and a concise one-line summary (`copilot/triage.py`), with deterministic escalation for safety, legal, and public-complaint terms.
- **Deterministic Policy Engine** — Order lookup, product search, refund windows, and payout math live in plain Python (`copilot/store.py`) and never rely solely on LLM prompts.
- **Security & Guardrails** — Input validation, jailbreak filtering, PII masking (`[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]`), canary leak detection, session-bound customer identity, rate limiting, and structured JSONL audit logging.

## Architecture

```mermaid
flowchart LR
    WebUI["Web UI (web/)"] --> API["FastAPI API (copilot/api.py)"]
    API --> CustomerAgent["Customer Agent (copilot/customer_agent.py)"]

    StaffCLI["Staff CLI (copilot/cli.py)"] --> StaffAgent["Staff Agent (copilot/agent.py)"]
    StaffCLI --> TicketDesk["Ticket Desk (copilot/tickets.py)"]

    CustomerAgent --> Guardrails["Guardrails & Middleware (copilot/safety.py)"]
    StaffAgent --> Guardrails

    CustomerAgent --> Store["Store Rules (copilot/store.py)"]
    StaffAgent --> Store
    CustomerAgent --> Knowledge["Help Search / Pinecone (copilot/knowledge.py)"]
    CustomerAgent --> Triage["Ticket Triage (copilot/triage.py)"]
    CustomerAgent --> TicketDesk
    TicketDesk --> DB["SQLite DB (db/)"]
    Store --> DB

    CustomerAgent --> Logs["JSONL Logs (logs/)"]
    StaffAgent --> Logs
    API --> Logs
    StaffCLI --> Logs

    Config["Config & Client Factory (copilot/config.py)"] -.-> CustomerAgent
    Config -.-> StaffAgent
    Config -.-> Knowledge
```

Only `copilot/config.py` instantiates chat models, embeddings, and vector clients. Every other module accepts them as dependencies, keeping business rules decoupled and enabling fully offline tests.

## Quick Start

### Prerequisites

- Python `3.12` or `3.13`
- [`uv`](https://docs.astral.sh/uv/)
- A Google AI Studio API key (`GOOGLE_API_KEY`)
- A Pinecone API key (`PINECONE_API_KEY`)

### 1. Clone and install

```bash
git clone https://github.com/akbarfarooq/Quick-Basket-Copilot.git
cd Quick-Basket-Copilot
uv sync
```

### 2. Configure environment

Copy `.env.example` to `.env` and set your keys:

```bash
cp .env.example .env
```

| Variable | Description | Default / Example |
|----------|-------------|-------------------|
| `GOOGLE_API_KEY` | Google AI Studio API key for Gemini chat and embeddings | *(required)* |
| `MODEL` | Chat model identifier | `google_genai:gemini-3.1-flash-lite` |
| `STORE_TODAY` | Reference date for policy and refund windows (`YYYY-MM-DD`) | `2026-12-21` |
| `REQUESTS_PER_MINUTE` | Client-side LLM rate limit | `6` |
| `EMBEDDING_MODEL` | Embedding model name | `gemini-embedding-001` |
| `EMBEDDING_DIM` | Output embedding vector dimension | `768` |
| `PINECONE_API_KEY` | Pinecone API key for help-center vector search | *(required)* |
| `PINECONE_INDEX` | Pinecone serverless index name | `quickbasket-help` |
| `PINECONE_CLOUD` | Pinecone cloud provider | `aws` |
| `PINECONE_REGION` | Pinecone region | `us-east-1` |
| `MIN_SCORE` | Minimum cosine similarity score for help results | `0.6` |
| `DB_PATH` | SQLite database file path | `db/quickbasket.db` |
| `FRONTEND_ORIGIN` | Allowed CORS origin for the web frontend | `http://localhost:3000` |
| `MAX_MESSAGES_PER_10_MIN` | Per-customer chat message limit per 10-minute window | `20` |

### 3. Verify model and vector store

```bash
uv run python -m copilot.config
uv run python -m copilot.config rag
```

### 4. Build the help-center index

```bash
uv run python -m copilot.cli rebuild-index
```

### 5. Run the customer web app and API

```bash
uv run uvicorn copilot.api:create_app --factory --reload --port 8000
```

Open `http://localhost:8000` in your browser.

### 6. Run the staff terminal copilot

```bash
uv run python -m copilot.cli chat
```

## CLI Reference

| Command | Description |
|---------|-------------|
| `uv run python -m copilot.cli chat` | Start an interactive staff support session with human-in-the-loop refund approval |
| `uv run python -m copilot.cli rebuild-index` | Rebuild the Pinecone index from `data/help/*.md` |
| `uv run python -m copilot.cli logs [--last N]` | Summarize structured logs or print the last `N` entries |
| `uv run python -m copilot.cli staff tickets` | List open tickets (urgent first, then oldest) |
| `uv run python -m copilot.cli staff ticket <ticket_id>` | Inspect full details of a ticket |
| `uv run python -m copilot.cli staff reply <ticket_id> "<message>"` | Post a staff reply to a ticket |
| `uv run python -m copilot.cli staff status <ticket_id> <status>` | Update a ticket's status |
| `uv run python -m copilot.cli staff approve <ticket_id>` | Re-validate store rules and approve a refund ticket |
| `uv run python -m copilot.cli staff reject <ticket_id> "<reason>"` | Reject a refund ticket with a reason |

## API Reference

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/api/health` | Public | Health check returning `{"status": "ok"}` |
| `POST` | `/api/login` | Public | Authenticate with `customer_id` and `last4` phone digits; returns a bearer session token |
| `POST` | `/api/logout` | Bearer | Revoke the active session token |
| `POST` | `/api/chat` | Bearer | Send `{ "chat_id", "message" }` to the customer assistant (rate-limited) |
| `GET` | `/api/tickets` | Bearer | List tickets belonging to the authenticated customer |

## Security & Guardrails

- **Session-bound identity**: The authenticated customer ID is injected from the bearer session into tool runtime context and is never accepted from model output, request bodies, or help pages.
- **Deterministic money controls**: Refund eligibility and amounts are computed and re-verified in `copilot/store.py`, and staff approval is required before any refund is paid.
- **Prompt and output protection**: Every turn runs input validation, jailbreak/prompt-injection blocking, canary leak detection, and regex PII redaction (`[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]`) before responses are returned or logged.
- **Abuse prevention**: Per-customer chat rate limiting and brute-force login lockout return HTTP `429` after repeated attempts within a 10-minute window (5 failed logins lock the ID).
- **Secret hygiene**: API keys and configuration live strictly in server-side `.env`. No credentials or secret values are exposed in `web/` or written to JSONL logs.

## Testing & Evaluations

Run the offline test suite (390 tests):

```bash
uv run pytest
```

All tests run offline without `.env` or network access using fake chat models, fake embeddings, mocked Pinecone clients, and FastAPI `TestClient`.

Run the live evaluation suite against the configured model:

```bash
uv run python -m evals.run_evals
```

Evaluation results are written to `evals/results.md`, and run logs are saved to `logs/eval.jsonl`.

## Project Structure

```text
quickbasket-copilot/
├── copilot/
│   ├── __init__.py          # Package marker
│   ├── agent.py             # Staff support agent, tools, and middleware
│   ├── api.py               # FastAPI server, auth, rate limiting, and static UI mount
│   ├── cli.py               # Terminal copilot, index builder, logs, and ticket desk CLI
│   ├── config.py            # Environment settings and model/vector client factory
│   ├── customer_agent.py    # Customer-facing agent with session-bound tools
│   ├── knowledge.py         # Help-center Markdown loader, chunker, and Pinecone search
│   ├── logs.py              # Structured JSONL logging and summary utilities
│   ├── safety.py            # Input validation, jailbreak checks, and PII masking
│   ├── store.py             # Deterministic order, product, and refund policy engine
│   ├── tickets.py           # SQLite-backed ticket desk and handover detection
│   └── triage.py            # Structured ticket classification and escalation rules
├── data/
│   ├── help/                # Markdown help-center articles indexed in Pinecone
│   ├── customers.json       # Sample customer records
│   ├── orders.json          # Sample order records
│   ├── policies.md          # Store policy reference
│   └── products.json        # Sample product catalog
├── evals/
│   ├── attacks.jsonl        # Adversarial evaluation prompts
│   ├── cases.jsonl          # Functional evaluation cases
│   ├── handover_cases.jsonl # Ticket handover evaluation cases
│   ├── help_cases.jsonl     # Help-center retrieval evaluation cases
│   ├── results.md           # Recorded evaluation report
│   └── run_evals.py         # Evaluation runner
├── tests/                   # Offline pytest suite and fakes
├── web/
│   ├── app.js               # Customer chat client logic
│   ├── index.html           # Customer web portal markup
│   └── styles.css           # Customer portal styling
├── .env.example             # Environment variable template
└── pyproject.toml           # Project metadata and uv dependencies
```
