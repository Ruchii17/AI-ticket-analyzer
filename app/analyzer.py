"""
Core ticket analysis logic.

Uses OpenAI with:
  - Structured Outputs (response_format with JSON schema) for deterministic JSON
  - Function / tool calling as a fallback demonstration layer
  - The Responses API (client.responses.parse) for automatic Pydantic parsing
"""

import json
import logging
from openai import AsyncOpenAI
# from openai.lib._parsing import type_to_response_format_param

from app.config import settings
from app.models import TicketAnalysis

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert customer support operations analyst.

Given a raw customer support ticket you must:
1. Write a concise 1-2 sentence summary of the customer's core problem.
2. Assign exactly ONE category from: Billing, Technical, Account, Shipping, Product, Refund, Security, General.
3. Set a priority level:
   - Critical: data loss, security breach, or complete service outage
   - High:     financial impact (charges, refunds) or account access blocked
   - Medium:   degraded experience, slow performance, partial feature loss
   - Low:      general questions, feature requests, minor UI issues
4. List 2-5 concrete, ordered next actions a support agent should take.

Return ONLY valid JSON matching the required schema. No markdown, no extra keys."""

ANALYSIS_TOOL = {
    "type": "function",
    "function": {
        "name": "analyze_ticket",
        "description": "Analyze a support ticket and return structured metadata",
        "parameters": {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": "Concise 1-2 sentence summary of the issue",
                },
                "category": {
                    "type": "string",
                    "enum": [
                        "Billing", "Technical", "Account", "Shipping",
                        "Product", "Refund", "Security", "General",
                    ],
                },
                "priority": {
                    "type": "string",
                    "enum": ["Low", "Medium", "High", "Critical"],
                },
                "next_actions": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 2,
                    "maxItems": 5,
                    "description": "Ordered next steps for the support agent",
                },
            },
            "required": ["summary", "category", "priority", "next_actions"],
            "additionalProperties": False,
        },
        "strict": True,
    },
}


class TicketAnalyzer:
    def __init__(self):
        settings.validate()
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.OPENAI_MODEL

    async def analyze(self, ticket_text: str) -> TicketAnalysis:
        """
        Primary path: Structured Outputs via response_format.
        Falls back to function/tool calling if structured outputs are unavailable.
        """
        try:
            return await self._analyze_structured(ticket_text)
        except Exception as primary_err:
            logger.warning(
                "Structured output path failed (%s), falling back to tool calling.",
                primary_err,
            )
            return await self._analyze_tool_calling(ticket_text)

    # ------------------------------------------------------------------
    # Path 1: Structured Outputs  (OpenAI Responses API + Pydantic parse)
    # ------------------------------------------------------------------
    async def _analyze_structured(self, ticket_text: str) -> TicketAnalysis:
        response = await self.client.beta.chat.completions.parse(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Ticket:\n{ticket_text}"},
            ],
            response_format=TicketAnalysis,
            temperature=0.1,
        )
        result = response.choices[0].message.parsed
        if result is None:
            raise ValueError("OpenAI returned a null parsed object")
        logger.info("Analysis completed via structured outputs path")
        return result

    # ------------------------------------------------------------------
    # Path 2: Function / Tool Calling  (manual JSON extraction)
    # ------------------------------------------------------------------
    async def _analyze_tool_calling(self, ticket_text: str) -> TicketAnalysis:
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Ticket:\n{ticket_text}"},
            ],
            tools=[ANALYSIS_TOOL],
            tool_choice={"type": "function", "function": {"name": "analyze_ticket"}},
            temperature=0.1,
        )

        tool_call = response.choices[0].message.tool_calls[0]
        raw_args = tool_call.function.arguments
        data = json.loads(raw_args)
        logger.info("Analysis completed via tool calling path")
        return TicketAnalysis(**data)
