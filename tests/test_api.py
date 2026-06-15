"""
Unit & integration tests for the Ticket Analyzer API.

Run with:  pytest tests/ -v
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.models import TicketAnalysis, TicketCategory, PriorityLevel

# ── Fixtures ──────────────────────────────────────────────────────────────────

MOCK_ANALYSIS = TicketAnalysis(
    summary="Customer upgraded but account remains on free plan and was charged twice.",
    category=TicketCategory.BILLING,
    priority=PriorityLevel.HIGH,
    next_actions=[
        "Verify payment records",
        "Check account subscription status",
        "Issue refund if duplicate charge confirmed",
    ],
)


@pytest.fixture
def client():
    """TestClient with TicketAnalyzer fully mocked out."""
    mock_inst = MagicMock()
    mock_inst.analyze = AsyncMock(return_value=MOCK_ANALYSIS)
    with patch("app.main.TicketAnalyzer", return_value=mock_inst):
        with TestClient(app) as c:
            yield c


# ── Health ────────────────────────────────────────────────────────────────────

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ── Single analyze ────────────────────────────────────────────────────────────

def test_analyze_success(client):
    payload = {
        "ticket": "I upgraded yesterday but my account still shows the free plan. "
                  "I have already been charged twice."
    }
    r = client.post("/analyze", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["category"] == "Billing"
    assert data["priority"] == "High"
    assert isinstance(data["next_actions"], list)
    assert len(data["next_actions"]) >= 1


def test_analyze_missing_ticket(client):
    r = client.post("/analyze", json={})
    assert r.status_code == 422


def test_analyze_ticket_too_short(client):
    r = client.post("/analyze", json={"ticket": "hi"})
    assert r.status_code == 422


def test_analyze_ticket_too_long(client):
    r = client.post("/analyze", json={"ticket": "x" * 6000})
    assert r.status_code == 422


# ── Batch analyze ─────────────────────────────────────────────────────────────

def test_batch_analyze(client):
    payload = {
        "tickets": [
            "I was charged twice for my subscription.",
            "The login page is broken on mobile.",
        ]
    }
    r = client.post("/analyze/batch", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert len(data["results"]) == 2


def test_batch_too_many(client):
    payload = {"tickets": ["ticket text"] * 11}
    r = client.post("/analyze/batch", json=payload)
    assert r.status_code == 400


# ── OpenAPI docs ──────────────────────────────────────────────────────────────

def test_openapi_schema(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    schema = r.json()
    assert "/analyze" in schema["paths"]
