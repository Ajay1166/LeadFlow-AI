"""Automated pytest suite for LeadFlow AI CRM workflow rules and AI resilience."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

# Ensure project root is importable regardless of working directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.activity_log import append_activity_log, load_activity_log
from modules.ai_assistant import (
    LeadAIAnalysis,
    analyze_all_leads_with_gemini,
    analyze_lead_with_gemini,
)
from modules.data_manager import (
    REFERENCE_DATE,
    get_default_sample_leads,
    load_leads,
    save_leads,
    update_lead_followup,
)
from modules.duplicate_detector import (
    detect_duplicates,
    normalize_email,
    normalize_phone,
)
from modules.followup import evaluate_all_followups, evaluate_followup
from modules.priority import prioritize_all_leads, score_lead_priority


def test_duplicate_detection_flags_l104_and_l105_without_deleting() -> None:
    """1. L-104 and L-105 must be flagged as duplicates with exact matching fields and never deleted."""
    leads = get_default_sample_leads()
    original_count = len(leads)

    report = detect_duplicates(leads)

    assert len(leads) == original_count == 5
    assert report["total_groups"] == 1
    assert set(report["flagged_lead_ids"]) == {"L-104", "L-105"}

    group = report["duplicate_groups"][0]
    assert set(group["lead_ids"]) == {"L-104", "L-105"}
    assert set(group["matched_fields"]) == {"email", "phone"}
    assert "email" in group["explanation"].lower()
    assert "phone" in group["explanation"].lower()
    assert "human review" in group["recommendation"].lower()
    assert report["lead_duplicate_map"]["L-101"]["is_duplicate"] is False


def test_email_and_phone_normalization_prevents_false_matches() -> None:
    """Normalization handles formatting/country codes accurately without false positives."""
    assert normalize_email("  AARAV@PixelNest.IN ") == "aarav@pixelnest.in"
    assert normalize_email("") is None
    assert normalize_email("not-an-email") is None

    # Same Indian mobile formatted differently should normalize identically
    assert normalize_phone("+91 98765 43210") == "+919876543210"
    assert normalize_phone("(+91) 98765-43210") == "+919876543210"
    assert normalize_phone("0091 9876543210") == "+919876543210"
    assert normalize_phone("09876543210") == "+919876543210"
    assert normalize_phone("9876543210") == "+919876543210"

    # Different explicit country code MUST NOT match +91
    assert normalize_phone("+1 98765 43210") == "+19876543210"
    assert normalize_phone("+1 98765 43210") != normalize_phone("+91 98765 43210")

    # Missing or short values should not generate matches
    assert normalize_phone(None) is None
    assert normalize_phone("123") is None


def test_overdue_followup_detection_for_l101() -> None:
    """2. L-101 (next_followup 2 Dec 2026) must be flagged overdue vs 4 Dec 2026."""
    leads = get_default_sample_leads()
    results = evaluate_all_followups(leads, reference_date=REFERENCE_DATE)

    l101 = results["L-101"]
    assert l101["followup_status"] == "Overdue"
    assert l101["is_overdue"] is True
    assert l101["days_overdue"] == 2
    assert l101["saved_followup"] == "2026-12-02"
    assert "demo" in l101["recommended_action"].lower()


def test_missing_followup_recommendations_for_l102_and_l103() -> None:
    """3. Missing follow-ups (L-102, L-103) receive sensible proposed dates and actions."""
    leads = get_default_sample_leads()
    results = evaluate_all_followups(leads, reference_date=REFERENCE_DATE)

    l102 = results["L-102"]
    assert l102["followup_status"] == "Missing"
    assert l102["saved_followup"] is None
    assert l102["proposed_followup"] == "2026-12-04"
    assert "availability" in l102["recommended_action"].lower()

    l103 = results["L-103"]
    assert l103["followup_status"] == "Missing"
    assert l103["saved_followup"] is None
    assert l103["proposed_followup"] == "2026-12-07"
    assert "portfolio" in l103["recommended_action"].lower()


def test_followup_date_boundaries() -> None:
    """Verify exact boundary behavior around 4 December 2026."""
    due_yesterday = {"id": "T-1", "name": "A", "note": "", "next_followup": "2026-12-03"}
    due_today = {"id": "T-2", "name": "B", "note": "", "next_followup": "2026-12-04"}
    due_tomorrow = {"id": "T-3", "name": "C", "note": "", "next_followup": "2026-12-05"}

    res_yesterday = evaluate_followup(due_yesterday, reference_date=REFERENCE_DATE)
    res_today = evaluate_followup(due_today, reference_date=REFERENCE_DATE)
    res_tomorrow = evaluate_followup(due_tomorrow, reference_date=REFERENCE_DATE)

    assert res_yesterday["followup_status"] == "Overdue"
    assert res_yesterday["days_overdue"] == 1

    assert res_today["followup_status"] == "Due Today"
    assert res_today["is_overdue"] is False

    assert res_tomorrow["followup_status"] == "Scheduled"
    assert res_tomorrow["is_overdue"] is False
    assert res_tomorrow["days_until_due"] == 1


def test_existing_followup_preservation_and_approval_guard(tmp_path: Path) -> None:
    """Existing follow-up dates are preserved and cannot be modified without explicit approval."""
    leads_file = tmp_path / "leads.json"
    save_leads(get_default_sample_leads(), file_path=leads_file)

    # Evaluation must never mutate saved dates
    loaded_before = load_leads(file_path=leads_file)
    _ = evaluate_all_followups(loaded_before, reference_date=REFERENCE_DATE)
    loaded_after = load_leads(file_path=leads_file)
    assert next(l for l in loaded_after if l["id"] == "L-101")["next_followup"] == "2026-12-02"
    assert next(l for l in loaded_after if l["id"] == "L-104")["next_followup"] == "2026-12-05"

    # Attempting update without approved=True must raise PermissionError
    with pytest.raises(PermissionError):
        update_lead_followup("L-101", "2026-12-04", file_path=leads_file, approved=False)

    # Verify still untouched
    still_preserved = load_leads(file_path=leads_file)
    assert next(l for l in still_preserved if l["id"] == "L-101")["next_followup"] == "2026-12-02"

    # Explicit approval updates safely
    outcome = update_lead_followup("L-102", "2026-12-04", file_path=leads_file, approved=True)
    assert outcome["previous_followup"] is None
    assert outcome["new_followup"] == "2026-12-04"


def test_low_urgency_classification_for_l103_and_ranking() -> None:
    """4. L-103 (exploring next quarter, stale contact) must classify as Low priority."""
    leads = get_default_sample_leads()
    priorities = prioritize_all_leads(leads, reference_date=REFERENCE_DATE)

    assert priorities["L-103"]["priority"] == "Low"
    assert "next quarter" in priorities["L-103"]["reason"].lower()

    assert priorities["L-101"]["priority"] == "High"
    assert priorities["L-104"]["priority"] == "High"
    assert priorities["L-101"]["score"] > priorities["L-103"]["score"]
    assert priorities["L-102"]["score"] > priorities["L-103"]["score"]
    assert priorities["L-104"]["score"] > priorities["L-103"]["score"]


def test_gemini_rate_limit_and_failure_do_not_break_rule_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    """5. Rate-limit, missing-key, and malformed Gemini responses fail gracefully while CRM rules work."""
    leads = get_default_sample_leads()

    # Case A: Missing API key
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with patch("modules.ai_assistant.load_dotenv"):
        missing_res = analyze_all_leads_with_gemini(leads, api_key=None)
    assert missing_res["overall_ok"] is False
    assert missing_res["status"] == "missing_api_key"
    assert "rule-based" in missing_res["error_message"].lower()

    # Case B: Simulated HTTP 429 Rate Limit / Quota Exhausted via mocked client
    mock_client_429 = MagicMock()
    mock_client_429.models.generate_content.side_effect = RuntimeError(
        "429 RESOURCE_EXHAUSTED: Quota exceeded for quota metric"
    )
    rate_res = analyze_all_leads_with_gemini(leads, client=mock_client_429)
    assert rate_res["overall_ok"] is False
    assert rate_res["status"] == "rate_limited"
    assert "429" in rate_res["error_message"]

    # Case C: Malformed JSON response from Gemini
    mock_client_bad_json = MagicMock()
    mock_client_bad_json.models.generate_content.return_value = SimpleNamespace(
        parsed=None,
        text="{not valid json",
    )
    bad_json_res = analyze_lead_with_gemini(leads[0], client=mock_client_bad_json)
    assert bad_json_res["ok"] is False
    assert bad_json_res["status"] == "invalid_response"

    # Case D: Valid structured response via mocked Gemini client
    valid_parsed = LeadAIAnalysis(
        summary="Kabir wants a product demo by Monday, 7 Dec with the decision-maker joining.",
        buying_intent="High",
        recommended_next_action="Confirm demo time slot for before 7 Dec.",
    )
    mock_client_ok = MagicMock()
    mock_client_ok.models.generate_content.return_value = SimpleNamespace(
        parsed=valid_parsed,
        text=valid_parsed.model_dump_json(),
    )
    ok_res = analyze_lead_with_gemini(leads[0], client=mock_client_ok)
    assert ok_res["ok"] is True
    assert ok_res["buying_intent"] == "High"
    assert "demo" in ok_res["summary"].lower()

    # Verify deterministic rule checks remain completely intact regardless of AI failure
    rule_priorities = prioritize_all_leads(leads, reference_date=REFERENCE_DATE)
    rule_duplicates = detect_duplicates(leads)
    rule_followups = evaluate_all_followups(leads, reference_date=REFERENCE_DATE)
    assert rule_priorities["L-101"]["priority"] == "High"
    assert set(rule_duplicates["flagged_lead_ids"]) == {"L-104", "L-105"}
    assert rule_followups["L-101"]["is_overdue"] is True


def test_activity_log_persistence(tmp_path: Path) -> None:
    """Activity log persists entries safely to local JSON."""
    log_path = tmp_path / "activity_log.json"
    entry = append_activity_log(
        action="Run CRM Checks",
        details="Checked 5 leads",
        outcome="Completed",
        log_path=log_path,
    )
    assert entry["action"] == "Run CRM Checks"
    loaded = load_activity_log(log_path=log_path)
    assert len(loaded) == 1
    assert loaded[0]["outcome"] == "Completed"
