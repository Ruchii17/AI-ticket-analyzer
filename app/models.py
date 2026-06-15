from pydantic import BaseModel, Field
from typing import List
from enum import Enum


class PriorityLevel(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class TicketCategory(str, Enum):
    BILLING = "Billing"
    TECHNICAL = "Technical"
    ACCOUNT = "Account"
    SHIPPING = "Shipping"
    PRODUCT = "Product"
    GENERAL = "General"
    SECURITY = "Security"
    REFUND = "Refund"


# --- Request ---

class TicketRequest(BaseModel):
    ticket: str = Field(
        ...,
        min_length=5,
        max_length=5000,
        description="Raw customer support ticket text",
        examples=["I upgraded yesterday but my account still shows the free plan."],
    )


# --- Response (also used as structured output schema for OpenAI) ---

class TicketAnalysis(BaseModel):
    summary: str = Field(
        ...,
        description="A concise one-to-two sentence summary of the customer issue",
    )
    category: TicketCategory = Field(
        ...,
        description="Primary category that best describes the ticket",
    )
    priority: PriorityLevel = Field(
        ...,
        description="Urgency level based on customer impact and financial risk",
    )
    next_actions: List[str] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="Ordered list of concrete next steps for the support agent",
    )


class TicketResponse(BaseModel):
    summary: str
    category: str
    priority: str
    next_actions: List[str]
