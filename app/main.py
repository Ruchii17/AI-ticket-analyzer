import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse

from app.config import settings
from app.models import TicketRequest, TicketResponse
from app.analyzer import TicketAnalyzer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

analyzer: TicketAnalyzer | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global analyzer
    logger.info("Starting up — initializing TicketAnalyzer …")
    analyzer = TicketAnalyzer()
    logger.info("TicketAnalyzer ready (model=%s)", settings.OPENAI_MODEL)
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    lifespan=lifespan,
)


# ── Global exception handler ──────────────────────────────────────────────────

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error. Please try again later."},
    )


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/health", tags=["Health"])
async def health():
    """Liveness probe endpoint."""
    return {"status": "ok", "version": settings.APP_VERSION}


# ── Core endpoint ─────────────────────────────────────────────────────────────

@app.post(
    "/analyze",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
    tags=["Tickets"],
    summary="Analyze a customer support ticket",
    description=(
        "Accepts a raw support ticket string and returns a structured analysis: "
        "summary, category, priority level, and suggested next actions."
    ),
)
async def analyze_ticket(payload: TicketRequest):
    if analyzer is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Analyzer not initialized yet. Try again shortly.",
        )

    try:
        result = await analyzer.analyze(payload.ticket)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except Exception as exc:
        logger.exception("Analyzer error")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OpenAI request failed: {exc}",
        )

    return TicketResponse(
        summary=result.summary,
        category=result.category.value,
        priority=result.priority.value,
        next_actions=result.next_actions,
    )


# ── Batch endpoint ────────────────────────────────────────────────────────────

from typing import List
from pydantic import BaseModel

class BatchRequest(BaseModel):
    tickets: List[str]

class BatchResponse(BaseModel):
    results: List[TicketResponse]

@app.post(
    "/analyze/batch",
    response_model=BatchResponse,
    tags=["Tickets"],
    summary="Analyze multiple tickets at once (max 10)",
)
async def analyze_batch(payload: BatchRequest):
    if analyzer is None:
        raise HTTPException(status_code=503, detail="Analyzer not ready.")
    if len(payload.tickets) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 tickets per batch.")

    import asyncio
    tasks = [analyzer.analyze(t) for t in payload.tickets]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    responses = []
    for r in results:
        if isinstance(r, Exception):
            responses.append(
                TicketResponse(
                    summary="Analysis failed",
                    category="General",
                    priority="Low",
                    next_actions=["Retry ticket analysis"],
                )
            )
        else:
            responses.append(
                TicketResponse(
                    summary=r.summary,
                    category=r.category.value,
                    priority=r.priority.value,
                    next_actions=r.next_actions,
                )
            )

    return BatchResponse(results=responses)
