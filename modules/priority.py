"""Deterministic rule-based lead prioritization for LeadFlow AI.

Keeps transparent business scoring completely separate from AI-generated buying intent.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from modules.data_manager import REFERENCE_DATE, parse_iso_date

HIGH_THRESHOLD = 60
MEDIUM_THRESHOLD = 30

_COMMERCIAL_ASK_TERMS = ("demo", "pricing", "quote", "proposal", "budget", "contract")
_CONCRETE_SCOPE_TERMS = (
    "per month",
    "episodes",
    "sessions",
    "needs a studio",
    "availability",
    "20+",
)
_DECISION_MAKER_TERMS = (
    "decision-maker",
    "decision maker",
    "ceo",
    "founder",
    "director",
    "vp",
    "head of",
)
_NEAR_DEADLINE_TERMS = (
    "by monday",
    "7 dec",
    "this week",
    "next week",
    "today",
    "tomorrow",
    "urgent",
    "asap",
)
_REPEAT_INQUIRY_TERMS = ("submitted the form again", "submitted again")
_EXPLORATORY_TERMS = ("exploring", "portfolio", "brochure", "just looking")
_LONG_HORIZON_TERMS = ("next quarter", "next year", "later this year", "no rush")


def _contains_any(text: str, terms: tuple[str, ...]) -> list[str]:
    """Return matching terms found case-insensitively in text."""
    lowered = text.lower()
    return [term for term in terms if term in lowered]


def score_lead_priority(
    lead: dict[str, Any],
    reference_date: date = REFERENCE_DATE,
) -> dict[str, Any]:
    """Classify a single lead as High, Medium, or Low priority using deterministic rules.

    Considers pipeline status, decision-maker presence, explicit buying intent,
    near-term deadlines, follow-up urgency, and engagement recency.
    """
    note = str(lead.get("note") or "")
    status = str(lead.get("status") or "New").strip()
    factors: list[dict[str, Any]] = []
    reason_clauses: list[str] = []
    score = 0

    # 1. Pipeline status
    status_points = {"Qualified": 15, "Contacted": 10, "New": 5}.get(status, 5)
    score += status_points
    factors.append(
        {
            "label": "Pipeline Status",
            "points": status_points,
            "detail": f"Status is '{status}'",
        }
    )

    # 2. Decision-maker involvement
    dm_hits = _contains_any(note, _DECISION_MAKER_TERMS)
    if dm_hits:
        score += 10
        factors.append(
            {
                "label": "Stakeholder Readiness",
                "points": 10,
                "detail": "Decision-maker involvement noted",
            }
        )
        reason_clauses.append("decision-maker joining")

    # 3. Explicit commercial intent & scope
    commercial_hits = _contains_any(note, _COMMERCIAL_ASK_TERMS)
    if commercial_hits:
        score += 20
        factors.append(
            {
                "label": "Explicit Buying Intent",
                "points": 20,
                "detail": f"Commercial ask ({', '.join(commercial_hits)})",
            }
        )
        reason_clauses.append(f"explicit {', '.join(commercial_hits)} request")

    scope_hits = _contains_any(note, _CONCRETE_SCOPE_TERMS)
    if scope_hits:
        scope_pts = 20 if not commercial_hits else 15
        score += scope_pts
        factors.append(
            {
                "label": "Concrete Requirement",
                "points": scope_pts,
                "detail": f"Specific scope ({', '.join(scope_hits)})",
            }
        )
        reason_clauses.append("concrete service scope")

    repeat_hits = _contains_any(note, _REPEAT_INQUIRY_TERMS)
    if repeat_hits:
        score += 15
        factors.append(
            {
                "label": "Repeat Inbound Activity",
                "points": 15,
                "detail": "Lead submitted the form again (needs duplicate review)",
            }
        )
        reason_clauses.append("repeat form submission requiring review")

    exploratory_hits = _contains_any(note, _EXPLORATORY_TERMS)
    if exploratory_hits:
        score -= 5
        factors.append(
            {
                "label": "Early Research Stage",
                "points": -5,
                "detail": f"Exploratory ask ({', '.join(exploratory_hits)})",
            }
        )
        reason_clauses.append("early-stage exploration")

    # 4. Timeline urgency & deadlines
    deadline_hits = _contains_any(note, _NEAR_DEADLINE_TERMS)
    if deadline_hits:
        score += 20
        factors.append(
            {
                "label": "Near-Term Deadline",
                "points": 20,
                "detail": f"Urgent timeline ({', '.join(deadline_hits)})",
            }
        )
        reason_clauses.append(f"near-term timeline ({', '.join(deadline_hits)})")

    horizon_hits = _contains_any(note, _LONG_HORIZON_TERMS)
    if horizon_hits:
        score -= 10
        factors.append(
            {
                "label": "Deferred Timeline",
                "points": -10,
                "detail": f"Long-horizon timing ({', '.join(horizon_hits)})",
            }
        )
        reason_clauses.append(f"deferred timeline ({', '.join(horizon_hits)})")

    # 5. Follow-up date urgency relative to reference_date
    next_followup = parse_iso_date(lead.get("next_followup"))
    if next_followup is not None:
        delta_days = (next_followup - reference_date).days
        if delta_days < 0:
            score += 15
            factors.append(
                {
                    "label": "Overdue Follow-up",
                    "points": 15,
                    "detail": f"Follow-up overdue by {abs(delta_days)} day(s)",
                }
            )
            reason_clauses.append(f"follow-up overdue by {abs(delta_days)} day(s)")
        elif delta_days <= 2:
            score += 10
            factors.append(
                {
                    "label": "Imminent Follow-up",
                    "points": 10,
                    "detail": f"Follow-up due in {delta_days} day(s)",
                }
            )
            reason_clauses.append("imminent scheduled follow-up")

    # 6. Engagement recency relative to reference_date
    last_contact = parse_iso_date(lead.get("last_contact"))
    if last_contact is not None:
        days_since = (reference_date - last_contact).days
        if 0 <= days_since <= 2:
            score += 10
            factors.append(
                {
                    "label": "Recent Engagement",
                    "points": 10,
                    "detail": f"Last contacted {days_since} day(s) ago",
                }
            )
        elif 3 <= days_since <= 7:
            score += 5
            factors.append(
                {
                    "label": "Active Engagement",
                    "points": 5,
                    "detail": f"Last contacted {days_since} day(s) ago",
                }
            )
        elif days_since >= 14:
            score -= 5
            factors.append(
                {
                    "label": "Stale Engagement",
                    "points": -5,
                    "detail": f"No contact for {days_since} day(s)",
                }
            )
            reason_clauses.append(f"no contact for {days_since} days")

    clamped_score = max(0, min(100, score))

    if clamped_score >= HIGH_THRESHOLD:
        priority = "High"
    elif clamped_score >= MEDIUM_THRESHOLD:
        priority = "Medium"
    else:
        priority = "Low"

    if reason_clauses:
        summary_reason = f"{status} lead with " + "; ".join(reason_clauses) + "."
    else:
        summary_reason = f"{status} lead scored {clamped_score}/100 based on engagement recency."

    return {
        "lead_id": lead.get("id", ""),
        "priority": priority,
        "score": clamped_score,
        "reason": summary_reason,
        "factors": factors,
    }


def prioritize_all_leads(
    leads: list[dict[str, Any]],
    reference_date: date = REFERENCE_DATE,
) -> dict[str, dict[str, Any]]:
    """Compute deterministic priority classifications for all leads keyed by lead ID."""
    return {
        str(lead.get("id", "")): score_lead_priority(lead, reference_date=reference_date)
        for lead in leads
    }
