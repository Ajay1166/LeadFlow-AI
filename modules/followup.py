"""Deterministic follow-up date evaluation and recommendation logic for LeadFlow AI.

Compares next follow-up dates against the fixed evaluation date (4 Dec 2026),
flags overdue items, recommends proposed dates/actions for missing follow-ups,
and strictly preserves existing saved follow-up dates unless human-approved.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from modules.data_manager import REFERENCE_DATE, parse_iso_date


def _recommend_for_missing_followup(
    lead: dict[str, Any],
    reference_date: date,
) -> tuple[str, str]:
    """Return (proposed_iso_date, recommended_action) for a lead without next_followup."""
    note = str(lead.get("note") or "")
    lowered = note.lower()
    name = str(lead.get("name") or "the lead")

    if any(term in lowered for term in ("submitted the form again", "submitted again")):
        proposed_date = (reference_date + timedelta(days=1)).isoformat()
        action = (
            f"Verify duplicate record for {name} against existing inquiry before outreach; "
            f"align on one unified follow-up after human review."
        )
        return proposed_date, action

    if any(term in lowered for term in ("next week", "availability", "this week", "urgent", "asap")):
        proposed_date = reference_date.isoformat()
        action = (
            f"Confirm studio availability with {name} today and share open slots for next week's sessions."
        )
        return proposed_date, action

    if any(term in lowered for term in ("portfolio", "next quarter", "exploring")):
        proposed_date = (reference_date + timedelta(days=3)).isoformat()
        action = (
            f"Share the portfolio with {name} as requested and schedule a light check-in for next-quarter planning."
        )
        return proposed_date, action

    if any(term in lowered for term in ("pricing", "quote", "proposal", "demo")):
        proposed_date = (reference_date + timedelta(days=1)).isoformat()
        action = f"Follow up with {name} to share requested pricing/demo details and confirm timeline."
        return proposed_date, action

    proposed_date = (reference_date + timedelta(days=2)).isoformat()
    action = f"Send a brief follow-up to {name} based on their latest note and confirm next steps."
    return proposed_date, action


def _recommend_for_existing_followup(
    lead: dict[str, Any],
    followup_status: str,
    days_delta: int,
    reference_date: date,
) -> tuple[str | None, str]:
    """Return (proposed_reschedule_iso_or_none, recommended_action) for a lead with a saved date."""
    note = str(lead.get("note") or "")
    lowered = note.lower()
    name = str(lead.get("name") or "the lead")
    saved_str = str(lead.get("next_followup"))

    if followup_status == "Overdue":
        overdue_days = abs(days_delta)
        proposed_recovery = reference_date.isoformat()
        if "demo" in lowered:
            action = (
                f"Follow up immediately ({overdue_days} day(s) overdue since {saved_str}): "
                f"confirm the demo slot before Monday, 7 Dec and ensure the decision-maker joins."
            )
        else:
            action = (
                f"Reach out immediately ({overdue_days} day(s) overdue since {saved_str}) "
                f"and get human approval to reschedule follow-up to {proposed_recovery}."
            )
        return proposed_recovery, action

    if followup_status == "Due Today":
        action = f"Complete today's scheduled follow-up ({saved_str}) with {name} based on their latest note."
        return None, action

    # Scheduled in the future
    if "pricing" in lowered:
        action = (
            f"Keep saved follow-up on {saved_str}; prepare pricing options for {name}'s "
            f"20+ episodes/month inquiry ahead of the call."
        )
    else:
        action = f"Keep saved follow-up on {saved_str} and prepare notes prior to outreach."
    return None, action


def evaluate_followup(
    lead: dict[str, Any],
    reference_date: date = REFERENCE_DATE,
) -> dict[str, Any]:
    """Evaluate a lead's follow-up status without mutating its saved next_followup."""
    saved_raw = lead.get("next_followup")
    saved_date = parse_iso_date(saved_raw)

    if saved_date is None:
        proposed_date, recommended_action = _recommend_for_missing_followup(
            lead, reference_date=reference_date
        )
        return {
            "lead_id": lead.get("id", ""),
            "saved_followup": None,
            "proposed_followup": proposed_date,
            "followup_status": "Missing",
            "is_overdue": False,
            "days_overdue": 0,
            "days_until_due": None,
            "requires_approval": True,
            "recommended_action": recommended_action,
            "preservation_note": "No saved date yet; proposed date awaits explicit human approval.",
        }

    days_delta = (saved_date - reference_date).days
    if days_delta < 0:
        status = "Overdue"
        is_overdue = True
        days_overdue = abs(days_delta)
        days_until_due = None
        preservation_note = (
            f"Existing saved date ({saved_date.isoformat()}) is preserved; "
            f"rescheduling requires explicit human approval."
        )
    elif days_delta == 0:
        status = "Due Today"
        is_overdue = False
        days_overdue = 0
        days_until_due = 0
        preservation_note = f"Existing saved date ({saved_date.isoformat()}) is preserved."
    else:
        status = "Scheduled"
        is_overdue = False
        days_overdue = 0
        days_until_due = days_delta
        preservation_note = f"Existing saved date ({saved_date.isoformat()}) is preserved."

    proposed_reschedule, recommended_action = _recommend_for_existing_followup(
        lead=lead,
        followup_status=status,
        days_delta=days_delta,
        reference_date=reference_date,
    )

    return {
        "lead_id": lead.get("id", ""),
        "saved_followup": saved_date.isoformat(),
        "proposed_followup": proposed_reschedule,
        "followup_status": status,
        "is_overdue": is_overdue,
        "days_overdue": days_overdue,
        "days_until_due": days_until_due,
        "requires_approval": proposed_reschedule is not None,
        "recommended_action": recommended_action,
        "preservation_note": preservation_note,
    }


def evaluate_all_followups(
    leads: list[dict[str, Any]],
    reference_date: date = REFERENCE_DATE,
) -> dict[str, dict[str, Any]]:
    """Evaluate follow-up statuses and proposals for all leads keyed by lead ID."""
    return {
        str(lead.get("id", "")): evaluate_followup(lead, reference_date=reference_date)
        for lead in leads
    }
