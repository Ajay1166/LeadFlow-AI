"""Google Gemini AI Lead Assistant using the official google-genai SDK.

Reads GEMINI_API_KEY from environment variables, requests structured JSON output
for lead note understanding, validates fields via Pydantic, and fails gracefully
without interrupting rule-based CRM checks.
"""

from __future__ import annotations

import json
import os
from typing import Any, Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError, field_validator

try:
    from google import genai
    from google.genai import errors as genai_errors
    from google.genai import types as genai_types
except ImportError:  # pragma: no cover - handled cleanly at runtime if SDK missing
    genai = None  # type: ignore[assignment]
    genai_errors = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
SUPPORTED_GEMINI_MODELS = (
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.0-flash",
)

SYSTEM_INSTRUCTION = (
    "You are a disciplined B2B CRM sales analyst. Analyze the provided lead record and note. "
    "Rules:\n"
    "1. Base every statement strictly on the provided lead fields and note. Do NOT invent budgets, "
    "dates, contact details, or requirements not present in the input.\n"
    "2. Provide a concise 1-2 line summary of what the lead needs.\n"
    "3. Classify buying_intent strictly as High, Medium, or Low.\n"
    "4. Recommend one practical, human-reviewed next action (never claim an email was sent)."
)


class LeadAIAnalysis(BaseModel):
    """Validated structured output schema returned by Gemini."""

    summary: str = Field(
        description="Concise 1-2 line summary strictly grounded in the lead note."
    )
    buying_intent: Literal["High", "Medium", "Low"] = Field(
        description="Buying intent level classified as High, Medium, or Low."
    )
    recommended_next_action: str = Field(
        description="One practical next action for the sales team to review."
    )

    @field_validator("summary", "recommended_next_action")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned

    @field_validator("buying_intent", mode="before")
    @classmethod
    def _normalize_intent(cls, value: Any) -> str:
        if not isinstance(value, str):
            raise ValueError("buying_intent must be a string.")
        normalized = value.strip().capitalize()
        if normalized not in {"High", "Medium", "Low"}:
            raise ValueError("buying_intent must be High, Medium, or Low.")
        return normalized


def get_configured_api_key(override_key: str | None = None) -> str | None:
    """Resolve GEMINI_API_KEY from optional override or environment/.env."""
    load_dotenv(override=False)
    candidate = override_key if override_key is not None else os.getenv("GEMINI_API_KEY")
    if not candidate:
        return None
    cleaned = candidate.strip()
    if not cleaned or cleaned == "your_gemini_api_key_here":
        return None
    return cleaned


def get_configured_model(override_model: str | None = None) -> str:
    """Resolve Gemini model name from override, GEMINI_MODEL env var, or default."""
    load_dotenv(override=False)
    candidate = (override_model or os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
    return candidate or DEFAULT_GEMINI_MODEL


def _create_genai_client(api_key: str) -> Any:
    """Instantiate the official google-genai Client."""
    if genai is None:
        raise RuntimeError(
            "The 'google-genai' package is not installed. Run: pip install google-genai"
        )
    return genai.Client(api_key=api_key)


def _classify_exception(exc: Exception) -> tuple[str, str]:
    """Map SDK, HTTP, and validation exceptions to clean statuses and user-facing messages."""
    if isinstance(exc, (ValidationError, json.JSONDecodeError)):
        return (
            "invalid_response",
            "Gemini returned a malformed or incomplete JSON response. Rule-based CRM checks remain active.",
        )

    if isinstance(exc, (ConnectionError, TimeoutError, OSError)):
        return (
            "network_error",
            f"Network error while contacting Gemini API ({type(exc).__name__}). Rule-based CRM checks remain active.",
        )

    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    message_lower = str(exc).lower()

    if status_code == 429 or any(
        token in message_lower
        for token in ("429", "rate limit", "rate_limit", "resource_exhausted", "quota")
    ):
        return (
            "rate_limited",
            "Gemini API rate limit or quota exceeded (HTTP 429 / RESOURCE_EXHAUSTED). "
            "Wait a moment before retrying; all rule-based CRM checks continue working.",
        )

    if status_code in (401, 403) or any(
        token in message_lower
        for token in ("api_key_invalid", "invalid api key", "permission_denied", "unauthorized", "401", "403")
    ):
        return (
            "auth_error",
            "Gemini API authentication failed. Please verify your GEMINI_API_KEY in .env or Settings.",
        )

    if any(
        token in message_lower
        for token in ("connection", "timed out", "timeout", "dns", "network", "unreachable")
    ):
        return (
            "network_error",
            "Unable to reach the Gemini API due to a network or timeout error. Rule-based CRM checks remain active.",
        )

    if genai_errors is not None and isinstance(exc, getattr(genai_errors, "APIError", ())):
        return (
            "api_error",
            f"Gemini API returned an error (status {status_code or 'unknown'}). Rule-based CRM checks remain active.",
        )

    return (
        "error",
        f"Unexpected AI analysis error ({type(exc).__name__}). Rule-based CRM checks remain active.",
    )


def _extract_validated_analysis(response: Any) -> LeadAIAnalysis:
    """Validate structured response from response.parsed or JSON response.text."""
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, LeadAIAnalysis):
        return parsed
    if isinstance(parsed, dict):
        return LeadAIAnalysis.model_validate(parsed)

    raw_text = getattr(response, "text", None)
    if not raw_text or not isinstance(raw_text, str):
        raise ValueError("Empty response from Gemini API.")

    cleaned_text = raw_text.strip()
    if cleaned_text.startswith("```"):
        cleaned_text = cleaned_text.strip("`")
        if cleaned_text.lower().startswith("json"):
            cleaned_text = cleaned_text[4:].strip()

    payload = json.loads(cleaned_text)
    return LeadAIAnalysis.model_validate(payload)


def analyze_lead_with_gemini(
    lead: dict[str, Any],
    api_key: str | None = None,
    model_name: str | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """Analyze a single lead note with Gemini and return structured, validated output.

    Never raises on API, quota, auth, network, or parsing failures; returns a
    structured result dictionary with `ok=False` and an informative `error_message`.
    """
    lead_id = str(lead.get("id", ""))
    resolved_model = get_configured_model(model_name)

    if client is None:
        resolved_key = get_configured_api_key(api_key)
        if not resolved_key:
            return {
                "lead_id": lead_id,
                "ok": False,
                "status": "missing_api_key",
                "model": resolved_model,
                "summary": None,
                "buying_intent": None,
                "recommended_next_action": None,
                "error_message": (
                    "GEMINI_API_KEY is not configured. Add it to your .env file (or Settings) "
                    "to enable AI analysis. Rule-based CRM checks remain fully functional."
                ),
            }
        try:
            client = _create_genai_client(resolved_key)
        except Exception as exc:
            status, message = _classify_exception(exc)
            return {
                "lead_id": lead_id,
                "ok": False,
                "status": status,
                "model": resolved_model,
                "summary": None,
                "buying_intent": None,
                "recommended_next_action": None,
                "error_message": message,
            }

    prompt = (
        "Analyze this CRM lead using only the facts below:\n"
        f"- Lead ID: {lead_id}\n"
        f"- Name: {lead.get('name', 'Unknown')}\n"
        f"- Company: {lead.get('company', 'Unknown')}\n"
        f"- Pipeline Status: {lead.get('status', 'Unknown')}\n"
        f"- Last Contact: {lead.get('last_contact') or 'Unknown'}\n"
        f"- Saved Next Follow-up: {lead.get('next_followup') or 'Not set'}\n"
        f"- Latest Note: {lead.get('note') or 'No note provided'}\n"
    )

    try:
        if genai_types is not None:
            config: Any = genai_types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                response_schema=LeadAIAnalysis,
                temperature=0.2,
            )
        else:
            config = {
                "system_instruction": SYSTEM_INSTRUCTION,
                "response_mime_type": "application/json",
                "response_schema": LeadAIAnalysis,
                "temperature": 0.2,
            }

        response = client.models.generate_content(
            model=resolved_model,
            contents=prompt,
            config=config,
        )
        validated = _extract_validated_analysis(response)
        return {
            "lead_id": lead_id,
            "ok": True,
            "status": "success",
            "model": resolved_model,
            "summary": validated.summary,
            "buying_intent": validated.buying_intent,
            "recommended_next_action": validated.recommended_next_action,
            "error_message": None,
        }
    except ValueError as exc:
        return {
            "lead_id": lead_id,
            "ok": False,
            "status": "invalid_response",
            "model": resolved_model,
            "summary": None,
            "buying_intent": None,
            "recommended_next_action": None,
            "error_message": f"Invalid AI response format: {exc}. Rule-based CRM checks remain active.",
        }
    except Exception as exc:
        status, message = _classify_exception(exc)
        return {
            "lead_id": lead_id,
            "ok": False,
            "status": status,
            "model": resolved_model,
            "summary": None,
            "buying_intent": None,
            "recommended_next_action": None,
            "error_message": message,
        }


def analyze_all_leads_with_gemini(
    leads: list[dict[str, Any]],
    api_key: str | None = None,
    model_name: str | None = None,
    client: Any | None = None,
) -> dict[str, Any]:
    """Run Gemini AI analysis across all leads with graceful batch error handling.

    Stops early if authentication fails or rate limit/quota is exhausted so we
    avoid spamming failing API calls, while preserving partial successes and
    ensuring rule-based CRM checks are unaffected.
    """
    resolved_model = get_configured_model(model_name)

    if client is None:
        resolved_key = get_configured_api_key(api_key)
        if not resolved_key:
            msg = (
                "GEMINI_API_KEY is not configured. Add it to your .env file (or Settings) "
                "to run AI lead analysis. All rule-based CRM checks continue to work normally."
            )
            return {
                "overall_ok": False,
                "status": "missing_api_key",
                "model": resolved_model,
                "error_message": msg,
                "results": {
                    str(lead.get("id", "")): {
                        "lead_id": str(lead.get("id", "")),
                        "ok": False,
                        "status": "missing_api_key",
                        "model": resolved_model,
                        "summary": None,
                        "buying_intent": None,
                        "recommended_next_action": None,
                        "error_message": msg,
                    }
                    for lead in leads
                },
                "analyzed_count": 0,
            }
        try:
            client = _create_genai_client(resolved_key)
        except Exception as exc:
            status, msg = _classify_exception(exc)
            return {
                "overall_ok": False,
                "status": status,
                "model": resolved_model,
                "error_message": msg,
                "results": {},
                "analyzed_count": 0,
            }

    results: dict[str, dict[str, Any]] = {}
    analyzed_count = 0
    first_error_status: str | None = None
    first_error_message: str | None = None

    for idx, lead in enumerate(leads):
        lead_id = str(lead.get("id", ""))
        result = analyze_lead_with_gemini(
            lead=lead,
            api_key=api_key,
            model_name=resolved_model,
            client=client,
        )
        results[lead_id] = result
        if result["ok"]:
            analyzed_count += 1
        else:
            if first_error_status is None:
                first_error_status = result["status"]
                first_error_message = result["error_message"]
            # Abort remaining calls on hard auth or rate-limit failures
            if result["status"] in {"auth_error", "rate_limited", "missing_api_key"}:
                for remaining in leads[idx + 1 :]:
                    rem_id = str(remaining.get("id", ""))
                    results[rem_id] = {
                        "lead_id": rem_id,
                        "ok": False,
                        "status": result["status"],
                        "model": resolved_model,
                        "summary": None,
                        "buying_intent": None,
                        "recommended_next_action": None,
                        "error_message": result["error_message"],
                    }
                break

    overall_ok = analyzed_count == len(leads) and len(leads) > 0
    overall_status = (
        "success"
        if overall_ok
        else ("partial_success" if analyzed_count > 0 else (first_error_status or "error"))
    )

    return {
        "overall_ok": overall_ok,
        "status": overall_status,
        "model": resolved_model,
        "error_message": first_error_message,
        "results": results,
        "analyzed_count": analyzed_count,
    }
