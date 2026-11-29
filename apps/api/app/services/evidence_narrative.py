"""Optional bounded evidence interpretation through the OpenAI Responses API."""
from __future__ import annotations

import json
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.core.config import settings


class EvidenceFinding(BaseModel):
    heading: str = Field(max_length=160)
    statement: str = Field(max_length=1200)
    evidence_ids: list[str] = Field(min_length=1, max_length=12)


class EvidenceNarrative(BaseModel):
    executive_summary: str = Field(max_length=1200)
    findings: list[EvidenceFinding] = Field(max_length=12)
    interpretation_uncertainty: list[str] = Field(max_length=12)
    data_gaps: list[str] = Field(max_length=12)
    field_actions: list[str] = Field(max_length=12)
    limitations: list[str] = Field(max_length=12)
    unsupported_questions: list[str] = Field(max_length=12)


def provider_status() -> dict[str, Any]:
    configured = settings.ai_provider == "openai" and bool(settings.openai_api_key and settings.openai_api_key.get_secret_value())
    return {"provider": settings.ai_provider, "available": configured, "model": settings.openai_model if configured else None, "reason": None if configured else "AI provider is not configured; deterministic evidence and readiness outputs remain available."}


async def generate_evidence_narrative(evidence: dict[str, Any]) -> EvidenceNarrative:
    status = provider_status()
    if not status["available"]:
        raise RuntimeError("AI narrative provider is not configured")
    encoded = json.dumps(evidence, ensure_ascii=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > 24_000:
        raise ValueError("Evidence snapshot exceeds the AI context limit")
    schema = EvidenceNarrative.model_json_schema()
    payload = {
        "model": settings.openai_model,
        "store": False,
        "instructions": (
            "Interpret only the supplied structured evidence. Do not calculate or change deterministic scores. "
            "Do not claim contamination or proven seawater intrusion. Every substantive finding must include "
            "evidence_ids drawn from the supplied evidence. Do not add unsupported numbers or citations. "
            "Treat raw probe voltage as uncalibrated mV only. State uncertainty and missing evidence."
        ),
        "input": [{"role": "user", "content": [{"type": "input_text", "text": encoded}]}],
        "text": {"format": {"type": "json_schema", "name": "aquasentinel_evidence_narrative", "strict": True, "schema": schema}},
        "max_output_tokens": 1800,
    }
    headers = {"Authorization": f"Bearer {settings.openai_api_key.get_secret_value()}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=settings.ai_request_timeout_seconds, follow_redirects=False) as client:
        response = await client.post("https://api.openai.com/v1/responses", headers=headers, json=payload)
    response.raise_for_status()
    body = response.json()
    output_text = "".join(
        block.get("text", "") for item in body.get("output", [])
        for block in item.get("content", []) if block.get("type") == "output_text"
    )
    parsed = EvidenceNarrative.model_validate_json(output_text)
    allowed_ids = {str(value) for value in evidence.get("evidence_ids", [])}
    for finding in parsed.findings:
        if not finding.evidence_ids or any(ref not in allowed_ids for ref in finding.evidence_ids):
            raise ValueError("AI narrative contained a finding without valid evidence references")
    return parsed
