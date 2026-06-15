# Architecture Documentation

## Architecture Diagram

```
+------------------+
|      Client      |
|  (curl / app /   |
|   integration)   |
+--------+---------+
         |
         | HTTP POST /analyze
         v
+------------------+        +------------------+
|    FastAPI App   |        |   Pydantic v2    |
|                  +------->|  Request/Response|
|  /health         |        |  Validation      |
|  /analyze        |        +------------------+
|  /analyze/batch  |
+--------+---------+
         |
         | async call
         v
+---------------------------+
|      TicketAnalyzer       |
|                           |
|  1. Structured Outputs    |  <-- primary path
|     (beta.parse +         |
|      Pydantic model)      |
|                           |
|  2. Tool/Function Calling |  <-- automatic fallback
|     (strict JSON schema)  |
+--------+------------------+
         |
         | HTTPS
         v
+------------------+
|   OpenAI API     |
|  gpt-4o-mini     |
+------------------+
         |
         v
+------------------+
|  TicketAnalysis  |
|  Pydantic model  |
|                  |
|  summary         |
|  category        |
|  priority        |
|  next_actions    |
+------------------+
```

### Batch flow

For `POST /analyze/batch`, up to 10 tickets are fired concurrently:

```
Client
  |
  | POST /analyze/batch  { "tickets": ["...", "..."] }
  v
FastAPI
  |
  | asyncio.gather(analyze(t1), analyze(t2), ...)
  |         |               |
  v         v               v
OpenAI   OpenAI   ...   OpenAI   (concurrent, not serial)
  |         |               |
  +---------+---···---------+
                |
                v
         BatchResponse
```

---

## Architecture Decisions

### Decision 1 — AI integration approach

| Option | Pros | Cons |
|---|---|---|
| **Structured Outputs + Tool Calling (chosen)** | Guaranteed valid JSON, Pydantic auto-parse, resilient with fallback | Slightly more code for two paths |
| Raw prompt + manual JSON parsing | Simplest to write | LLM can hallucinate keys, invalid JSON crashes pipeline |
| LangChain / LlamaIndex | Lots of built-in abstractions | Heavy dependency, hides what the API is actually doing, harder to debug |
| Instructor library | Clean Pydantic integration | Extra dependency wrapping the same OpenAI feature |

**Why chosen:** Structured Outputs via `beta.chat.completions.parse()` gives a hard schema guarantee from OpenAI — the response either matches the Pydantic model or raises an error, never silently returns malformed data. Tool calling as a fallback means the system degrades gracefully if the primary path has an issue. No extra libraries needed beyond the official OpenAI SDK.

---

### Decision 2 — Web framework

| Option | Pros | Cons |
|---|---|---|
| **FastAPI (chosen)** | Native async, auto Swagger docs, Pydantic built-in, fast | Slightly more setup than Flask |
| Flask | Widely known, minimal | Sync by default, no built-in validation, manual docs |
| Django REST Framework | Batteries included, auth, ORM | Way too heavy for a single-purpose API |
| Starlette (raw) | Lightweight, same async core as FastAPI | No automatic docs, more manual wiring |

**Why chosen:** The OpenAI client is async, and the batch endpoint fires multiple calls concurrently with `asyncio.gather()` — a sync framework like Flask would block on each call and serial-ize the batch. FastAPI's async support is native, not bolted on. Pydantic v2 integration and auto-generated Swagger UI are also practical wins during development and review.

---

### Decision 3 — Containerisation strategy

| Option | Pros | Cons |
|---|---|---|
| **Multi-stage Docker build (chosen)** | Small final image, no build tools in prod | Slightly more complex Dockerfile |
| Single-stage Docker build | Simpler Dockerfile | Final image carries build deps (gcc, etc.), larger and wider attack surface |
| No Docker, bare deployment | Nothing to learn | Environment-dependent, harder to reproduce |
| Kubernetes + Helm | Scalable, production-grade | Overkill for an MVP; adds significant operational overhead |

**Why chosen:** Multi-stage build keeps the runtime image lean — the `builder` stage installs compilers and build deps, the `runtime` stage copies only the installed packages. The app also runs as a non-root user for basic security hygiene, which is easy to add at this stage and hard to retrofit later.
