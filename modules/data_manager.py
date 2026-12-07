"""Data persistence and safe lead update utilities for LeadFlow AI."""

from __future__ import annotations

import copy
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

# Fixed evaluation date specified by the assignment (4 December 2026).
REFERENCE_DATE = date(2026, 12, 4)

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LEADS_PATH = BASE_DIR / "data" / "leads.json"

DEFAULT_SAMPLE_LEADS: list[dict[str, Any]] = [
    {
        "id": "L-101",
        "name": "Kabir Shah",
        "company": "BrightPath Consulting",
        "status": "Qualified",
        "note": "Wants a demo by Monday, 7 Dec. The decision-maker will join.",
        "email": None,
        "phone": None,
        "last_contact": "2026-12-01",
        "next_followup": "2026-12-02",
    },
    {
        "id": "L-102",
        "name": "Mira Joshi",
        "company": "EchoWorks",
        "status": "New",
        "note": "Needs a studio for 4 sessions next week. Asked about availability.",
        "email": None,
        "phone": None,
        "last_contact": "2026-12-04",
        "next_followup": None,
    },
    {
        "id": "L-103",
        "name": "Riya Shah",
        "company": "Northstar Media",
        "status": "Contacted",
        "note": "Exploring options for next quarter. Asked for a portfolio.",
        "email": None,
        "phone": None,
        "last_contact": "2026-11-20",
        "next_followup": None,
    },
    {
        "id": "L-104",
        "name": "Aarav Mehta",
        "company": "PixelNest Studio",
        "status": "New",
        "note": "Wants 20+ podcast episodes per month and asked for pricing.",
        "email": "aarav@pixelnest.in",
        "phone": "+91 98765 43210",
        "last_contact": "2026-12-03",
        "next_followup": "2026-12-05",
    },
    {
        "id": "L-105",
        "name": "Aarav Mehta",
        "company": "PixelNest Studio",
        "status": "New",
        "note": "Submitted the form again.",
        "email": "aarav@pixelnest.in",
        "phone": "+91 98765 43210",
        "last_contact": "2026-12-04",
        "next_followup": None,
    },
]


def get_default_sample_leads() -> list[dict[str, Any]]:
    """Return a deep copy of the five canonical assignment sample leads."""
    return copy.deepcopy(DEFAULT_SAMPLE_LEADS)


def parse_iso_date(value: Any) -> date | None:
    """Parse an ISO YYYY-MM-DD date string or date/datetime into a date object."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None

    cleaned = value.strip()
    if not cleaned or cleaned.lower() in {"null", "none", "not set", "n/a"}:
        return None

    try:
        return date.fromisoformat(cleaned)
    except ValueError:
        return None


def load_leads(file_path: Path | str | None = None) -> list[dict[str, Any]]:
    """Load leads from local JSON persistence."""
    path = Path(file_path) if file_path is not None else DEFAULT_LEADS_PATH
    if not path.exists():
        raise FileNotFoundError(f"Leads file not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON list of leads in {path}")

    return [dict(item) for item in data]


def save_leads(leads: list[dict[str, Any]], file_path: Path | str | None = None) -> None:
    """Persist leads safely to local JSON storage."""
    path = Path(file_path) if file_path is not None else DEFAULT_LEADS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        json.dump(leads, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    tmp_path.replace(path)


def reset_to_sample_leads(file_path: Path | str | None = None) -> list[dict[str, Any]]:
    """Restore the JSON file to the original five assignment sample leads."""
    sample = get_default_sample_leads()
    save_leads(sample, file_path=file_path)
    return sample


def update_lead_followup(
    lead_id: str,
    new_followup_date: str | date,
    file_path: Path | str | None = None,
    approved: bool = False,
) -> dict[str, Any]:
    """Update a lead's next_followup date ONLY when explicit human approval is granted.

    Refuses to modify or overwrite any follow-up date unless ``approved=True``.
    """
    if not approved:
        raise PermissionError(
            "Follow-up dates cannot be updated or overwritten without explicit human approval."
        )

    parsed_new = parse_iso_date(new_followup_date)
    if parsed_new is None:
        raise ValueError(f"Invalid follow-up date provided: {new_followup_date!r}")

    leads = load_leads(file_path=file_path)
    target_lead: dict[str, Any] | None = None
    for lead in leads:
        if lead.get("id") == lead_id:
            target_lead = lead
            break

    if target_lead is None:
        raise KeyError(f"Lead ID not found: {lead_id}")

    previous_followup = target_lead.get("next_followup")
    target_lead["next_followup"] = parsed_new.isoformat()
    save_leads(leads, file_path=file_path)

    return {
        "lead_id": lead_id,
        "name": target_lead.get("name", ""),
        "previous_followup": previous_followup,
        "new_followup": target_lead["next_followup"],
    }
