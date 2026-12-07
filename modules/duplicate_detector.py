"""Deterministic duplicate lead detection using normalized email and phone values.

Flags potential duplicates and explains the exact matching fields without ever
automatically merging, modifying, or deleting CRM records.
"""

from __future__ import annotations

import re
from collections import defaultdict
from itertools import combinations
from typing import Any


def normalize_email(email: str | None) -> str | None:
    """Normalize an email address safely without introducing false matches.

    Strips surrounding whitespace and converts to lowercase. Returns None if
    empty or malformed (missing '@' or domain).
    """
    if email is None or not isinstance(email, str):
        return None

    cleaned = email.strip().lower()
    if not cleaned or "@" not in cleaned:
        return None

    local_part, _, domain_part = cleaned.partition("@")
    if not local_part or "." not in domain_part:
        return None

    return f"{local_part}@{domain_part}"


def normalize_phone(phone: str | None, default_country_code: str = "91") -> str | None:
    """Normalize a phone number carefully across spaces, formatting, and country codes.

    - Strips spaces, dashes, parentheses, and dots.
    - Converts international '00' prefix to '+'.
    - Preserves explicit country codes (e.g. '+1...' vs '+91...') so different
      country codes never falsely match.
    - Applies `default_country_code` only to 10-digit local numbers or 11-digit
      trunk-prefixed ('0...') local numbers without an explicit country code.
    """
    if phone is None or not isinstance(phone, str):
        return None

    cleaned = re.sub(r"[\s\-\(\)\.]+", "", phone.strip())
    if not cleaned:
        return None

    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]

    if cleaned.startswith("+"):
        digits = re.sub(r"\D", "", cleaned[1:])
        if len(digits) < 7:
            return None
        return f"+{digits}"

    digits = re.sub(r"\D", "", cleaned)
    if len(digits) < 7:
        return None

    if len(digits) == 10:
        return f"+{default_country_code}{digits}"
    if len(digits) == 11 and digits.startswith("0"):
        return f"+{default_country_code}{digits[1:]}"
    if digits.startswith(default_country_code) and len(digits) == 10 + len(default_country_code):
        return f"+{digits}"

    return digits


def detect_duplicates(leads: list[dict[str, Any]]) -> dict[str, Any]:
    """Identify potential duplicate leads by normalized email and/or phone number.

    Does not mutate, merge, or delete any lead record. Returns grouped duplicate
    findings, per-lead flags, and explicit human-review recommendations.
    """
    normalized_by_id: dict[str, dict[str, str | None]] = {}
    lead_by_id: dict[str, dict[str, Any]] = {}

    for lead in leads:
        lead_id = str(lead.get("id", ""))
        lead_by_id[lead_id] = lead
        normalized_by_id[lead_id] = {
            "email": normalize_email(lead.get("email")),
            "phone": normalize_phone(lead.get("phone")),
        }

    # Build adjacency graph for matched pairs and record exact matched fields.
    adjacency: dict[str, set[str]] = defaultdict(set)
    pair_matches: list[dict[str, Any]] = []

    lead_ids = [str(lead.get("id", "")) for lead in leads]
    for id_a, id_b in combinations(lead_ids, 2):
        norm_a = normalized_by_id[id_a]
        norm_b = normalized_by_id[id_b]

        matched_fields: list[str] = []
        match_values: dict[str, str] = {}

        if norm_a["email"] and norm_a["email"] == norm_b["email"]:
            matched_fields.append("email")
            match_values["email"] = norm_a["email"]

        if norm_a["phone"] and norm_a["phone"] == norm_b["phone"]:
            matched_fields.append("phone")
            match_values["phone"] = norm_a["phone"]

        if matched_fields:
            adjacency[id_a].add(id_b)
            adjacency[id_b].add(id_a)
            pair_matches.append(
                {
                    "lead_ids": [id_a, id_b],
                    "matched_fields": matched_fields,
                    "match_values": match_values,
                }
            )

    # Connected components for duplicate groups
    visited: set[str] = set()
    duplicate_groups: list[dict[str, Any]] = []

    for lead_id in lead_ids:
        if lead_id in visited or lead_id not in adjacency:
            continue

        stack = [lead_id]
        component: list[str] = []
        while stack:
            current = stack.pop()
            if current in visited:
                continue
            visited.add(current)
            component.append(current)
            stack.extend(adjacency[current] - visited)

        # Preserve original lead ordering
        component_ordered = [lid for lid in lead_ids if lid in set(component)]
        group_pairs = [
            pair
            for pair in pair_matches
            if pair["lead_ids"][0] in component_ordered and pair["lead_ids"][1] in component_ordered
        ]

        all_fields: list[str] = []
        combined_values: dict[str, str] = {}
        for pair in group_pairs:
            for field in pair["matched_fields"]:
                if field not in all_fields:
                    all_fields.append(field)
                    combined_values[field] = pair["match_values"][field]

        field_descriptions = [
            f"{field} ({combined_values[field]})" for field in all_fields
        ]
        explanation = (
            f"Leads {', '.join(component_ordered)} share identical normalized "
            f"{' and '.join(field_descriptions)}."
        )
        recommendation = (
            f"Human review required: verify whether {', '.join(component_ordered)} belong to the "
            f"same contact before consolidating notes manually. Never auto-merge or delete records."
        )

        duplicate_groups.append(
            {
                "group_id": f"DUP-{len(duplicate_groups) + 1}",
                "lead_ids": component_ordered,
                "matched_fields": all_fields,
                "match_values": combined_values,
                "explanation": explanation,
                "recommendation": recommendation,
                "records": [lead_by_id[lid] for lid in component_ordered],
            }
        )

    flagged_lead_ids = [lid for lid in lead_ids if lid in adjacency]
    lead_duplicate_map: dict[str, dict[str, Any]] = {}

    for lid in lead_ids:
        if lid in adjacency:
            group = next(g for g in duplicate_groups if lid in g["lead_ids"])
            peers = [other for other in group["lead_ids"] if other != lid]
            lead_duplicate_map[lid] = {
                "is_duplicate": True,
                "duplicate_group_id": group["group_id"],
                "peer_ids": peers,
                "matched_fields": group["matched_fields"],
                "match_values": group["match_values"],
                "explanation": group["explanation"],
                "recommendation": group["recommendation"],
            }
        else:
            lead_duplicate_map[lid] = {
                "is_duplicate": False,
                "duplicate_group_id": None,
                "peer_ids": [],
                "matched_fields": [],
                "match_values": {},
                "explanation": "No matching email or phone found across other leads.",
                "recommendation": "No duplicate review needed.",
            }

    return {
        "duplicate_groups": duplicate_groups,
        "flagged_lead_ids": flagged_lead_ids,
        "lead_duplicate_map": lead_duplicate_map,
        "total_flagged": len(flagged_lead_ids),
        "total_groups": len(duplicate_groups),
    }
