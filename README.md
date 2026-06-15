# 🎫 Ticket Analyzer API

AI-powered customer support ticket analysis using FastAPI + OpenAI Structured Outputs.

---

## Table of Contents
- [Architecture Overview](#architecture-overview)
- [Tech Stack](#tech-stack)
- [API Reference](#api-reference)
- [Quickstart (Local)](#quickstart-local)
- [Docker Setup](#docker-setup)
- [Environment Variables](#environment-variables)
- [Running Tests](#running-tests)
- [OpenAI Integration Details](#openai-integration-details)
- [Git Commit History Strategy](#git-commit-history-strategy)

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                        Client                           │
│            (curl / frontend / integration)              │
└─────────────────────┬───────────────────────────────────┘
                      │ HTTP POST /analyze
                      ▼
┌─────────────────────────────────────────────────────────┐
│                    FastAPI App                          │
│  ┌──────────────┐  ┌─────────────┐  ┌────────────────┐ │
│  │   /health    │  │  /analyze   │  │ /analyze/batch │ │
│  └──────────────┘  └──────┬──────┘  └───────┬────────┘ │
│                           │                  │          │
│              ┌────────────▼──────────────────▼──────┐   │
│              │         TicketAnalyzer               │   │
│              │  1. Try Structured Outputs path      │   │
│              │  2. Fallback → Tool Calling path     │   │
│              └────────────────────┬────────────────-┘   │
└───────────────────────────────────┼─────────────────────┘
                                    │ HTTPS
                                    ▼
                    ┌────────────────────────────┐
                    │       OpenAI API           │
                    │   model: gpt-4o-mini       │
                    │   /v1/chat/completions     │
                    └────────────────────────────┘
```

### Request Lifecycle

```
Client Request
     │
     ▼
FastAPI router validates request (Pydantic)
     │
     ▼
TicketAnalyzer.analyze(ticket_text)
     │
     ├──► [Primary] client.beta.chat.completions.parse()
     │         Structured Outputs → automatic Pydantic parse
     │         response_format=TicketAnalysis
     │
     └──► [Fallback] client.chat.completions.create()
               Tool Calling: force-calls analyze_ticket()
               Extracts JSON from tool_calls[0].function.arguments
     │
     ▼
TicketAnalysis (Pydantic model validated)
     │
     ▼
FastAPI serializes → JSON response to client
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| API Framework | FastAPI 0.111 |
| ASGI Server | Uvicorn |
| Data Validation | Pydantic v2 |
| AI Provider | OpenAI (`gpt-4o-mini`) |
| AI Techniques | Structured Outputs, Tool Calling, Responses API |
| Container | Docker (multi-stage build) |
| Testing | pytest + httpx TestClient |

---

## API Reference

### `POST /analyze`

Analyze a single support ticket.

**Request body:**
```json
{
  "ticket": "I upgraded yesterday but my account still shows the free plan. I have already been charged twice."
}
```

**Response `200 OK`:**
```json
{
  "summary": "Customer upgraded but account remains on free plan and was charged twice.",
  "category": "Billing",
  "priority": "High",
  "next_actions": [
    "Verify payment records",
    "Check account subscription status",
    "Issue refund if duplicate charge confirmed"
  ]
}
```

**Category values:** `Billing` | `Technical` | `Account` | `Shipping` | `Product` | `General` | `Security` | `Refund`

**Priority values:** `Low` | `Medium` | `High` | `Critical`

---

### `POST /analyze/batch`

Analyze up to 10 tickets concurrently.

**Request body:**
```json
{
  "tickets": [
    "I was charged twice for my subscription.",
    "The login page is broken on mobile."
  ]
}
```

**Response `200 OK`:**
```json
{
  "results": [
    { "summary": "...", "category": "Billing", "priority": "High", "next_actions": [...] },
    { "summary": "...", "category": "Technical", "priority": "Medium", "next_actions": [...] }
  ]
}
```

---

### `GET /health`

Liveness probe.

```json
{ "status": "ok", "version": "1.0.0" }
```

---

### Interactive Docs

Swagger UI: `http://localhost:8000/docs`
ReDoc: `http://localhost:8000/redoc`

---

## Quickstart (Local)

```bash
# 1. Clone
git clone <repo-url>
cd ticket-analyzer

# 2. Create virtualenv
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 3. Install deps
pip install -r requirements.txt

# 4. Configure
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 5. Run
uvicorn app.main:app --reload
```

Visit `http://localhost:8000/docs` to try it interactively.

---

## Docker Setup

### Build and run with Docker Compose (recommended)

```bash
# Set your API key
export OPENAI_API_KEY=sk-...

# Build + start
docker compose up --build

# Stop
docker compose down
```

### Manual Docker commands

```bash
# Build
docker build -t ticket-analyzer .

# Run
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=sk-... \
  ticket-analyzer
```

### Verify the container is healthy

```bash
curl http://localhost:8000/health
# → {"status":"ok","version":"1.0.0"}
```

---

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENAI_API_KEY` | ✅ | — | Your OpenAI secret key |
| `OPENAI_MODEL` | ❌ | `gpt-4o-mini` | OpenAI model to use |

---

## Running Tests

```bash
# Install test deps (included in requirements.txt)
pip install -r requirements.txt

# Run all tests
pytest tests/ -v

# With coverage
pytest tests/ -v --cov=app --cov-report=term-missing
```

---

## OpenAI Integration Details

### Structured Outputs (primary path)

Uses `client.beta.chat.completions.parse()` with `response_format=TicketAnalysis`.

OpenAI guarantees the response matches the Pydantic schema — no manual JSON parsing needed.

```python
response = await client.beta.chat.completions.parse(
    model="gpt-4o-mini",
    messages=[...],
    response_format=TicketAnalysis,  # Pydantic model → JSON Schema
)
result = response.choices[0].message.parsed  # Already a TicketAnalysis instance
```

### Function/Tool Calling (fallback path)

Forces a call to a custom `analyze_ticket` function defined with a strict JSON Schema. The arguments are extracted and validated by Pydantic.

```python
response = await client.chat.completions.create(
    model="gpt-4o-mini",
    tools=[ANALYSIS_TOOL],
    tool_choice={"type": "function", "function": {"name": "analyze_ticket"}},
)
data = json.loads(response.choices[0].message.tool_calls[0].function.arguments)
result = TicketAnalysis(**data)
```

---

## Git Commit History Strategy

This project follows conventional commits with clear, intentional messages:

```
Initial FastAPI scaffold
Add Pydantic models and config
Add OpenAI integration with structured outputs
Add tool calling fallback path
Add batch analysis endpoint
Add response validation
Add Docker support
Add test suite
Improve prompt reliability
Update documentation
```
