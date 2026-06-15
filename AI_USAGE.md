# AI Usage Documentation

This project was built with AI assistance. This document is a transparent record
of which tools were used, how, and what was reviewed and validated manually.

---

## AI Tools Used

- **Claude (Anthropic)** — primary tool used throughout the project

---

## How They Were Used

| Area | What AI helped with |
|---|---|
| **Project scaffold** | Initial FastAPI app structure, folder layout, and `__init__.py` wiring |
| **Pydantic models** | Drafting `TicketRequest`, `TicketAnalysis`, and enum types for category and priority |
| **OpenAI integration** | Boilerplate for `client.beta.chat.completions.parse()` and the tool calling fallback pattern |
| **System prompt** | First draft of the ticket analysis prompt with priority level definitions |
| **Dockerfile** | Multi-stage build structure, non-root user setup, and healthcheck command |
| **docker-compose.yml** | Service definition and environment variable wiring |
| **Test suite** | Initial test cases and mock fixture structure using `unittest.mock` |
| **README** | Documentation structure, API reference tables, and quickstart commands |
| **architecture.md** | Architecture diagram (ASCII) and decision table structure |

---

## What Was Reviewed and Validated Manually

Everything AI produced was read, understood, and in several cases corrected before being committed.

**Prompt logic (`analyzer.py`)**
The system prompt defines how the model assigns priority levels — Critical vs High vs Medium vs Low. This was reviewed carefully because it directly affects the quality of every response. The definitions were refined to be concrete and unambiguous (e.g. "financial impact" → High, "complete outage" → Critical) rather than vague.

**Dual-path fallback design**
The decision to have structured outputs as primary and tool calling as fallback — rather than the other way around — was a deliberate architectural choice made manually. AI generated both implementations; the ordering and error handling logic was reasoned through and written by hand.

**Test mocking strategy**
The initial test fixture used `patch("app.main.analyzer")` which failed because the lifespan handler instantiates a real `TicketAnalyzer` before the patch takes effect. This was diagnosed and fixed manually by patching `TicketAnalyzer` at the class level instead (`patch("app.main.TicketAnalyzer", return_value=mock_inst)`).

**Error handling and HTTP status codes**
The choice of 502 (Bad Gateway) for upstream OpenAI failures, 422 for validation errors, and 503 for analyzer not ready were manually decided — the AI defaulted to 500 for everything.

**Docker security**
The non-root user (`useradd -m appuser`) and multi-stage build boundary were reviewed to confirm the runtime image doesn't carry build tools into production.

**Git commit structure**
Each commit message and the order of commits was chosen manually to tell a coherent story of how the project was built, matching the convention requested.

---

## Takeaway

AI was used to accelerate boilerplate and surface options faster. Every design decision, the architecture rationale, error handling logic, and test debugging were done with genuine understanding — not copied blindly.
