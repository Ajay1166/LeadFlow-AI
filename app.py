"""LeadFlow AI — Streamlit CRM Workflow Automation Dashboard."""

from __future__ import annotations

import html
import json
from datetime import date, datetime, timezone
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.activity_log import (
    append_activity_log,
    clear_activity_log,
    load_activity_log,
)
from modules.ai_assistant import (
    DEFAULT_GEMINI_MODEL,
    SUPPORTED_GEMINI_MODELS,
    analyze_all_leads_with_gemini,
    analyze_lead_with_gemini,
    get_configured_api_key,
    get_configured_model,
)
from modules.data_manager import (
    REFERENCE_DATE,
    load_leads,
    parse_iso_date,
    reset_to_sample_leads,
    update_lead_followup,
)
from modules.duplicate_detector import detect_duplicates
from modules.followup import evaluate_all_followups
from modules.priority import prioritize_all_leads

st.set_page_config(
    page_title="LeadFlow AI | CRM Workflow Automation",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }

    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stHeader"] {
        background-color: #F4F7FB !important;
        color: #0F172A !important;
    }

    /* High-contrast text in the main workspace */
    [data-testid="stMain"] h1,
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3,
    [data-testid="stMain"] h4,
    [data-testid="stMain"] h5,
    [data-testid="stMain"] h6,
    [data-testid="stMain"] p,
    [data-testid="stMain"] li,
    [data-testid="stMain"] label,
    [data-testid="stMain"] .stMarkdown,
    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stMain"] [data-testid="stMetricLabel"],
    [data-testid="stMain"] [data-testid="stMetricValue"] {
        color: #0F172A;
    }

    [data-testid="stMain"] [data-testid="stCaptionContainer"] p {
        color: #475569 !important;
    }

    /* Preserve white text inside the dark navy hero banner and overdue badges */
    .lf-header-banner,
    .lf-header-banner * {
        color: #FFFFFF !important;
    }
    .lf-header-banner .lf-header-subtitle {
        color: #DBEAFE !important;
    }
    .badge-overdue {
        background: #DC2626 !important;
        color: #FFFFFF !important;
    }

    /* High-contrast buttons in the main workspace */
    [data-testid="stMain"] .stButton > button[kind="primary"],
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"] {
        background-color: #1D4ED8 !important;
        color: #FFFFFF !important;
        border: 1px solid #1E40AF !important;
        font-weight: 600 !important;
    }
    [data-testid="stMain"] .stButton > button[kind="primary"] *,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"] * {
        color: #FFFFFF !important;
    }
    [data-testid="stMain"] .stButton > button[kind="primary"]:hover,
    [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover {
        background-color: #1E40AF !important;
    }

    [data-testid="stMain"] .stButton > button:not([kind="primary"]),
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"],
    [data-testid="stMain"] .stDownloadButton > button {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border: 1px solid #94A3B8 !important;
        font-weight: 600 !important;
    }
    [data-testid="stMain"] .stButton > button:not([kind="primary"]) *,
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"] *,
    [data-testid="stMain"] .stDownloadButton > button * {
        color: #0F172A !important;
    }
    [data-testid="stMain"] .stButton > button:not([kind="primary"]):hover,
    [data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover,
    [data-testid="stMain"] .stDownloadButton > button:hover {
        background-color: #EFF6FF !important;
        border-color: #2563EB !important;
        color: #1E3A8A !important;
    }

    /* Inputs, selectboxes, and expanders on light surfaces */
    [data-testid="stMain"] [data-baseweb="input"] input,
    [data-testid="stMain"] [data-baseweb="select"] > div,
    [data-testid="stMain"] [data-testid="stExpander"] {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
        border-color: #CBD5E1 !important;
    }
    [data-testid="stMain"] [data-testid="stExpander"] summary,
    [data-testid="stMain"] [data-testid="stExpander"] summary * {
        color: #0F172A !important;
    }
    [data-testid="stMain"] code {
        background-color: #EFF6FF !important;
        color: #1E3A8A !important;
        padding: 0.12rem 0.35rem;
        border-radius: 4px;
        border: 1px solid #BFDBFE;
    }
    .lf-card,
    .lf-card p,
    .lf-card strong,
    .lf-card h4 {
        color: #0F172A;
    }

    /* Sidebar dark navy styling with crisp light text */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0B1630 0%, #102347 100%) !important;
        border-right: 1px solid #1E3A8A;
    }
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stMarkdown {
        color: #F1F5F9 !important;
    }
    section[data-testid="stSidebar"] code {
        background-color: #1E3A8A !important;
        color: #FFFFFF !important;
        padding: 0.12rem 0.35rem;
        border-radius: 4px;
    }
    section[data-testid="stSidebar"] .stRadio label {
        padding: 0.35rem 0.5rem;
        border-radius: 8px;
        transition: background 0.15s ease;
    }
    section[data-testid="stSidebar"] .stRadio label:hover {
        background-color: rgba(37, 99, 235, 0.25);
    }
    section[data-testid="stSidebar"] .stButton button {
        background-color: #2563EB !important;
        color: #FFFFFF !important;
        border: 1px solid #60A5FA !important;
        font-weight: 600 !important;
    }
    section[data-testid="stSidebar"] .stButton button * {
        color: #FFFFFF !important;
    }
    section[data-testid="stSidebar"] .stButton button:hover {
        background-color: #1D4ED8 !important;
    }

    .lf-header-banner {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 65%, #2563EB 100%);
        padding: 1.4rem 1.75rem;
        border-radius: 14px;
        color: #FFFFFF;
        margin-bottom: 1.25rem;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
    }
    .lf-header-title {
        font-size: 1.65rem;
        font-weight: 700;
        margin: 0;
        letter-spacing: -0.02em;
        color: #FFFFFF;
    }
    .lf-header-subtitle {
        font-size: 0.92rem;
        color: #CBD5E1;
        margin-top: 0.3rem;
        margin-bottom: 0;
    }

    .lf-kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 4px solid #2563EB;
        border-radius: 12px;
        padding: 1.05rem 1.2rem;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }
    .lf-kpi-card.danger { border-top-color: #DC2626; }
    .lf-kpi-card.warning { border-top-color: #D97706; }
    .lf-kpi-card.navy { border-top-color: #1E3A8A; }

    .lf-kpi-label {
        font-size: 0.78rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #64748B;
        margin-bottom: 0.35rem;
    }
    .lf-kpi-value {
        font-size: 1.95rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.1;
    }
    .lf-kpi-meta {
        font-size: 0.8rem;
        color: #475569;
        margin-top: 0.35rem;
    }

    .lf-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1.15rem 1.25rem;
        margin-bottom: 0.9rem;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
    }

    .lf-badge {
        display: inline-block;
        padding: 0.18rem 0.6rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        line-height: 1.4;
        margin-right: 0.35rem;
    }
    .badge-high { background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; }
    .badge-medium { background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }
    .badge-low { background: #E0F2FE; color: #075985; border: 1px solid #7DD3FC; }
    .badge-overdue { background: #DC2626; color: #FFFFFF; }
    .badge-missing { background: #FFF7ED; color: #C2410C; border: 1px solid #FDBA74; }
    .badge-scheduled { background: #ECFDF5; color: #065F46; border: 1px solid #6EE7B7; }
    .badge-dup { background: #EDE9FE; color: #5B21B6; border: 1px solid #C4B5FD; }
    .badge-unique { background: #F1F5F9; color: #475569; border: 1px solid #CBD5E1; }

    .lf-section-title {
        font-size: 1.08rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0.25rem 0 0.75rem 0;
    }
    .lf-muted {
        color: #64748B;
        font-size: 0.86rem;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _init_session_state() -> None:
    """Initialize Streamlit session state defaults cleanly."""
    defaults: dict[str, Any] = {
        "nav_page": "Dashboard",
        "ai_results": {},
        "ai_batch_status": None,
        "last_check_timestamp": None,
        "checks_run_count": 0,
        "session_api_key": "",
        "selected_model": get_configured_model(),
        "run_ai_with_checks": True,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _esc(value: Any) -> str:
    """HTML-escape untrusted display text safely."""
    return html.escape(str(value if value is not None else ""))


def _priority_badge(priority: str) -> str:
    cls = {
        "High": "badge-high",
        "Medium": "badge-medium",
        "Low": "badge-low",
    }.get(priority, "badge-low")
    return f'<span class="lf-badge {cls}">{_esc(priority)} Priority</span>'


def _followup_badge(status: str) -> str:
    cls = {
        "Overdue": "badge-overdue",
        "Missing": "badge-missing",
        "Due Today": "badge-medium",
        "Scheduled": "badge-scheduled",
    }.get(status, "badge-unique")
    return f'<span class="lf-badge {cls}">{_esc(status)}</span>'


def _duplicate_badge(is_dup: bool, peers: list[str]) -> str:
    if is_dup:
        peer_str = ", ".join(peers)
        return f'<span class="lf-badge badge-dup">Duplicate ({_esc(peer_str)})</span>'
    return '<span class="lf-badge badge-unique">Unique</span>'


def _get_effective_api_key() -> str | None:
    """Return session-provided API key if set, else environment/.env GEMINI_API_KEY."""
    session_key = (st.session_state.get("session_api_key") or "").strip()
    if session_key:
        return session_key
    return get_configured_api_key()


def _compute_rule_checks(leads: list[dict[str, Any]]) -> dict[str, Any]:
    """Run all deterministic rule-based CRM checks without mutating lead records."""
    priorities = prioritize_all_leads(leads, reference_date=REFERENCE_DATE)
    duplicates = detect_duplicates(leads)
    followups = evaluate_all_followups(leads, reference_date=REFERENCE_DATE)
    return {
        "priorities": priorities,
        "duplicates": duplicates,
        "followups": followups,
    }


def _execute_crm_checks(
    leads: list[dict[str, Any]],
    include_ai: bool = True,
    source_label: str = "Manual Run CRM Checks",
) -> dict[str, Any]:
    """Run rule-based checks (always) and optionally Gemini AI analysis, then log outcome."""
    checks = _compute_rule_checks(leads)
    high_count = sum(1 for item in checks["priorities"].values() if item["priority"] == "High")
    overdue_count = sum(1 for item in checks["followups"].values() if item["is_overdue"])
    missing_count = sum(
        1 for item in checks["followups"].values() if item["followup_status"] == "Missing"
    )
    dup_count = checks["duplicates"]["total_flagged"]

    st.session_state["last_check_timestamp"] = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )
    st.session_state["checks_run_count"] += 1

    append_activity_log(
        action="Run CRM Checks (Rule Engine)",
        details=(
            f"{source_label}: evaluated {len(leads)} leads against {REFERENCE_DATE.isoformat()} — "
            f"{high_count} High priority, {overdue_count} overdue, {missing_count} missing follow-up, "
            f"{dup_count} duplicate record(s) flagged."
        ),
        outcome="Completed",
        actor="System / User Triggered",
        metadata={
            "total_leads": len(leads),
            "high_priority": high_count,
            "overdue_followups": overdue_count,
            "missing_followups": missing_count,
            "duplicate_records_flagged": dup_count,
        },
    )

    if include_ai:
        api_key = _get_effective_api_key()
        model_name = st.session_state.get("selected_model", DEFAULT_GEMINI_MODEL)
        batch_result = analyze_all_leads_with_gemini(
            leads=leads,
            api_key=api_key,
            model_name=model_name,
        )
        st.session_state["ai_results"] = batch_result.get("results", {})
        st.session_state["ai_batch_status"] = batch_result

        if batch_result["overall_ok"]:
            append_activity_log(
                action="Gemini AI Lead Analysis",
                details=f"Analyzed {batch_result['analyzed_count']} leads using {model_name}.",
                outcome="Success",
                actor="Gemini AI",
            )
        else:
            append_activity_log(
                action="Gemini AI Lead Analysis",
                details=batch_result.get("error_message") or "AI analysis did not complete.",
                outcome=f"Fallback ({batch_result['status']})",
                actor="Gemini AI",
            )

    return checks


def _build_leads_dataframe(
    leads: list[dict[str, Any]],
    checks: dict[str, Any],
) -> pd.DataFrame:
    """Create a structured Pandas DataFrame combining lead fields and check outputs."""
    rows: list[dict[str, Any]] = []
    for lead in leads:
        lid = str(lead.get("id", ""))
        prio = checks["priorities"][lid]
        fu = checks["followups"][lid]
        dup = checks["duplicates"]["lead_duplicate_map"][lid]

        dup_label = (
            f"Duplicate ({', '.join(dup['peer_ids'])})"
            if dup["is_duplicate"]
            else "Unique"
        )
        rows.append(
            {
                "ID": lid,
                "Name": lead.get("name", ""),
                "Company": lead.get("company", ""),
                "Status": lead.get("status", ""),
                "Priority": prio["priority"],
                "Score": prio["score"],
                "Last Contact": lead.get("last_contact") or "Not set",
                "Saved Follow-up": fu["saved_followup"] or "Not set",
                "Proposed Follow-up": fu["proposed_followup"] or "—",
                "Follow-up Status": fu["followup_status"],
                "Duplicate Status": dup_label,
                "Note": lead.get("note", ""),
                "Is Duplicate": dup["is_duplicate"],
            }
        )
    return pd.DataFrame(rows)


def _render_followup_approval_widget(
    lead: dict[str, Any],
    fu_info: dict[str, Any],
    key_prefix: str,
) -> None:
    """Render safe human-approval control for setting or updating a follow-up date."""
    lead_id = str(lead["id"])
    saved = fu_info["saved_followup"]
    proposed = fu_info["proposed_followup"]

    default_target = (
        parse_iso_date(proposed)
        or parse_iso_date(saved)
        or REFERENCE_DATE
    )

    col_date, col_action = st.columns([1.2, 2.0])
    with col_date:
        chosen_date = st.date_input(
            "Approved Follow-up Date",
            value=default_target,
            key=f"{key_prefix}_date_{lead_id}",
        )

    overwrite_confirmed = True
    if saved is not None:
        overwrite_confirmed = st.checkbox(
            f"I explicitly approve overwriting existing saved date ({saved})",
            value=False,
            key=f"{key_prefix}_confirm_{lead_id}",
        )

    with col_action:
        st.write("")
        btn_label = (
            "Approve & Update Saved Follow-up"
            if saved is not None
            else "Approve & Save Follow-up Date"
        )
        if st.button(btn_label, key=f"{key_prefix}_btn_{lead_id}", type="primary"):
            if saved is not None and not overwrite_confirmed:
                st.warning(
                    "Existing follow-up date preserved. Check the approval box above before overwriting."
                )
            else:
                result = update_lead_followup(
                    lead_id=lead_id,
                    new_followup_date=chosen_date,
                    approved=True,
                )
                prev_label = result["previous_followup"] or "Not set"
                append_activity_log(
                    action="Human-Approved Follow-up Update",
                    details=(
                        f"Updated {lead_id} ({lead['name']}) next_followup from "
                        f"{prev_label} to {result['new_followup']}."
                    ),
                    outcome="Saved to JSON",
                    actor="Sales User (Approved)",
                    metadata=result,
                )
                st.success(
                    f"Saved follow-up for {lead_id} updated to {result['new_followup']}."
                )
                st.rerun()


def _render_lead_detail_card(
    lead: dict[str, Any],
    checks: dict[str, Any],
    ai_results: dict[str, Any],
    key_prefix: str,
) -> None:
    """Render full detail view for a single lead, separating deterministic rules from AI."""
    lid = str(lead["id"])
    prio = checks["priorities"][lid]
    fu = checks["followups"][lid]
    dup = checks["duplicates"]["lead_duplicate_map"][lid]
    ai_res = ai_results.get(lid)

    st.markdown(
        f"""
        <div class="lf-card">
            <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:0.5rem;">
                <div>
                    <h4 style="margin:0; color:#0F172A;">{_esc(lid)} · {_esc(lead.get('name'))}</h4>
                    <div class="lf-muted">{_esc(lead.get('company'))} · Pipeline Status: <strong>{_esc(lead.get('status'))}</strong></div>
                </div>
                <div>
                    {_priority_badge(prio['priority'])}
                    {_followup_badge(fu['followup_status'])}
                    {_duplicate_badge(dup['is_duplicate'], dup['peer_ids'])}
                </div>
            </div>
            <p style="margin-top:0.75rem; margin-bottom:0.5rem; color:#1E293B;">
                <strong>Latest Note:</strong> {_esc(lead.get('note'))}
            </p>
            <div class="lf-muted">
                <strong>Email:</strong> {_esc(lead.get('email') or 'Not provided')} &nbsp;|&nbsp;
                <strong>Phone:</strong> {_esc(lead.get('phone') or 'Not provided')} &nbsp;|&nbsp;
                <strong>Last Contact:</strong> {_esc(lead.get('last_contact') or 'Not set')} &nbsp;|&nbsp;
                <strong>Saved Follow-up:</strong> {_esc(fu['saved_followup'] or 'Not set')} &nbsp;|&nbsp;
                <strong>Proposed Follow-up:</strong> {_esc(fu['proposed_followup'] or 'None')}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("##### Deterministic Rule Evaluation")
        st.markdown(f"**Rule Priority:** {prio['priority']} ({prio['score']}/100)")
        st.markdown(f"**Rule Reason:** {prio['reason']}")
        st.markdown(f"**Follow-up Action:** {fu['recommended_action']}")
        if dup["is_duplicate"]:
            st.warning(f"**Duplicate Alert:** {dup['explanation']} {dup['recommendation']}")
        with st.expander("View Transparent Score Breakdown"):
            for factor in prio["factors"]:
                sign = "+" if factor["points"] >= 0 else ""
                st.write(f"- **{factor['label']}** ({sign}{factor['points']} pts): {factor['detail']}")

    with c2:
        st.markdown("##### Gemini AI Note Analysis")
        if ai_res is None:
            st.info(
                "AI analysis has not been run yet for this lead. Click **Run CRM Checks** or "
                "**Analyze Selected Lead with Gemini**."
            )
            if st.button(f"Analyze {lid} with Gemini", key=f"{key_prefix}_run_ai_{lid}"):
                res = analyze_lead_with_gemini(
                    lead=lead,
                    api_key=_get_effective_api_key(),
                    model_name=st.session_state.get("selected_model", DEFAULT_GEMINI_MODEL),
                )
                st.session_state["ai_results"][lid] = res
                append_activity_log(
                    action=f"Gemini AI Single-Lead Analysis ({lid})",
                    details=res.get("summary") if res["ok"] else (res.get("error_message") or "Failed"),
                    outcome="Success" if res["ok"] else f"Error ({res['status']})",
                    actor="Gemini AI",
                )
                st.rerun()
        elif ai_res["ok"]:
            st.markdown(f"**AI Buying Intent:** `{ai_res['buying_intent']}` *(Model: {ai_res['model']})*")
            st.markdown(f"**AI Summary:** {ai_res['summary']}")
            st.markdown(f"**AI Next Action:** {ai_res['recommended_next_action']}")
        else:
            st.error(ai_res["error_message"])

    if fu["requires_approval"]:
        with st.expander(f"Human Approval: Set/Update Follow-up Date for {lid}", expanded=False):
            st.caption(fu["preservation_note"])
            _render_followup_approval_widget(lead, fu, key_prefix=f"{key_prefix}_detail")


def render_sidebar(leads: list[dict[str, Any]], checks: dict[str, Any]) -> str:
    """Render sidebar navigation, evaluation context, and quick status."""
    with st.sidebar:
        st.markdown("## ⚡ LeadFlow AI")
        st.caption("AI-Powered CRM Workflow Automation")
        st.markdown("---")

        pages = [
            "Dashboard",
            "All Leads",
            "AI Lead Assistant",
            "Duplicate Detection",
            "Follow-up Reminders",
            "Activity Log",
            "Settings",
        ]
        current_idx = pages.index(st.session_state["nav_page"]) if st.session_state["nav_page"] in pages else 0
        selected = st.radio("Navigation", pages, index=current_idx)
        st.session_state["nav_page"] = selected

        st.markdown("---")
        st.markdown(f"**Evaluation Date:** `{REFERENCE_DATE.strftime('%d %b %Y')}`")
        api_key_ready = _get_effective_api_key() is not None
        st.markdown(
            f"**Gemini API:** `{'Configured' if api_key_ready else 'Not Configured'}`"
        )
        if not api_key_ready:
            st.caption("Rule-based CRM checks remain 100% active without an API key.")

        if st.session_state["last_check_timestamp"]:
            st.caption(f"Last check run: {st.session_state['last_check_timestamp']}")

        if st.button("Run CRM Checks", use_container_width=True, key="sidebar_run_checks"):
            _execute_crm_checks(
                leads,
                include_ai=st.session_state.get("run_ai_with_checks", True),
                source_label="Sidebar Run CRM Checks",
            )
            st.rerun()

        return selected


def render_top_banner(leads: list[dict[str, Any]]) -> None:
    """Render top SaaS banner with prominent Run CRM Checks action button."""
    col_title, col_btn = st.columns([3.4, 1.1])
    with col_title:
        st.markdown(
            f"""
            <div class="lf-header-banner">
                <div class="lf-header-title">LeadFlow AI — Sales CRM Workflow Assistant</div>
                <p class="lf-header-subtitle">
                    Deterministic prioritization, normalized duplicate detection, follow-up tracking
                    (Evaluation Date: {REFERENCE_DATE.strftime('%d %B %Y')}), and Gemini AI note insights
                    with human-in-the-loop safety.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_btn:
        st.write("")
        run_ai_toggle = st.checkbox(
            "Include Gemini AI",
            value=st.session_state.get("run_ai_with_checks", True),
            key="top_include_ai",
            help="When enabled and GEMINI_API_KEY is set, runs Gemini AI note analysis alongside rule-based checks.",
        )
        st.session_state["run_ai_with_checks"] = run_ai_toggle
        if st.button("▶ Run CRM Checks", type="primary", use_container_width=True, key="top_run_checks"):
            _execute_crm_checks(
                leads,
                include_ai=run_ai_toggle,
                source_label="Dashboard Run CRM Checks",
            )
            st.rerun()


def render_ai_status_banner() -> None:
    """Display graceful AI status banner if AI batch ran with errors or missing key."""
    batch = st.session_state.get("ai_batch_status")
    if not batch:
        return
    if batch["overall_ok"]:
        st.success(
            f"Gemini AI analyzed all {batch['analyzed_count']} leads using `{batch['model']}`."
        )
    elif batch["status"] == "missing_api_key":
        st.info(batch["error_message"])
    else:
        st.warning(batch.get("error_message") or "Gemini AI unavailable. Rule-based CRM checks remain active.")


def render_dashboard_page(leads: list[dict[str, Any]], checks: dict[str, Any]) -> None:
    """Render main Executive Dashboard view."""
    render_ai_status_banner()

    priorities = checks["priorities"]
    followups = checks["followups"]
    duplicates = checks["duplicates"]
    ai_results = st.session_state.get("ai_results", {})

    total_leads = len(leads)
    high_priority_count = sum(1 for p in priorities.values() if p["priority"] == "High")
    overdue_count = sum(1 for f in followups.values() if f["is_overdue"])
    dup_flagged_count = duplicates["total_flagged"]
    dup_groups_count = duplicates["total_groups"]

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            f"""
            <div class="lf-kpi-card navy">
                <div class="lf-kpi-label">Total Leads</div>
                <div class="lf-kpi-value">{total_leads}</div>
                <div class="lf-kpi-meta">Active CRM sample records</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f"""
            <div class="lf-kpi-card">
                <div class="lf-kpi-label">High Priority</div>
                <div class="lf-kpi-value">{high_priority_count}</div>
                <div class="lf-kpi-meta">Deterministic intent & urgency rules</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""
            <div class="lf-kpi-card danger">
                <div class="lf-kpi-label">Overdue Follow-ups</div>
                <div class="lf-kpi-value">{overdue_count}</div>
                <div class="lf-kpi-meta">Compared vs {REFERENCE_DATE.strftime('%d %b %Y')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            f"""
            <div class="lf-kpi-card warning">
                <div class="lf-kpi-label">Potential Duplicates</div>
                <div class="lf-kpi-value">{dup_flagged_count}</div>
                <div class="lf-kpi-meta">{dup_groups_count} duplicate pair(s) flagged</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")
    df = _build_leads_dataframe(leads, checks)

    chart_col, alerts_col = st.columns([1.25, 1.35])
    with chart_col:
        st.markdown('<div class="lf-section-title">Lead Priority Distribution</div>', unsafe_allow_html=True)
        prio_order = ["High", "Medium", "Low"]
        prio_counts = (
            df["Priority"]
            .value_counts()
            .reindex(prio_order, fill_value=0)
            .reset_index()
        )
        prio_counts.columns = ["Priority", "Leads"]
        fig = px.bar(
            prio_counts,
            x="Priority",
            y="Leads",
            color="Priority",
            text="Leads",
            color_discrete_map={
                "High": "#1E3A8A",
                "Medium": "#2563EB",
                "Low": "#93C5FD",
            },
        )
        fig.update_layout(
            height=290,
            margin=dict(l=10, r=10, t=15, b=10),
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            showlegend=False,
            xaxis_title="",
            yaxis_title="Number of Leads",
            yaxis=dict(dtick=1, gridcolor="#E2E8F0"),
        )
        fig.update_traces(textposition="outside")
        st.plotly_chart(fig, use_container_width=True)

    with alerts_col:
        st.markdown('<div class="lf-section-title">Flagged Issues & Recommended Actions</div>', unsafe_allow_html=True)
        for lead in leads:
            lid = lead["id"]
            fu = followups[lid]
            dup = duplicates["lead_duplicate_map"][lid]
            prio = priorities[lid]
            if fu["is_overdue"] or fu["followup_status"] == "Missing" or dup["is_duplicate"]:
                badges = _priority_badge(prio["priority"]) + _followup_badge(fu["followup_status"])
                if dup["is_duplicate"]:
                    badges += _duplicate_badge(True, dup["peer_ids"])
                st.markdown(
                    f"""
                    <div class="lf-card" style="padding:0.8rem 1rem; margin-bottom:0.55rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                            <strong>{_esc(lid)} · {_esc(lead['name'])} ({_esc(lead['company'])})</strong>
                            <span>{badges}</span>
                        </div>
                        <div style="font-size:0.85rem; color:#334155; margin-top:0.35rem;">
                            <strong>Action:</strong> {_esc(fu['recommended_action'])}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.markdown('<div class="lf-section-title">Lead Management Table</div>', unsafe_allow_html=True)
    f1, f2, f3, f4 = st.columns([1.6, 1.0, 1.0, 1.0])
    with f1:
        search_q = st.text_input("Search leads", placeholder="ID, name, company, or note...", key="dash_search")
    with f2:
        prio_filter = st.multiselect("Priority", ["High", "Medium", "Low"], default=["High", "Medium", "Low"], key="dash_prio")
    with f3:
        status_options = sorted(df["Status"].unique().tolist())
        status_filter = st.multiselect("Status", status_options, default=status_options, key="dash_status")
    with f4:
        dup_filter = st.selectbox("Duplicate Status", ["All", "Duplicates Only", "Unique Only"], key="dash_dup")

    filtered = df[df["Priority"].isin(prio_filter) & df["Status"].isin(status_filter)]
    if dup_filter == "Duplicates Only":
        filtered = filtered[filtered["Is Duplicate"]]
    elif dup_filter == "Unique Only":
        filtered = filtered[~filtered["Is Duplicate"]]

    if search_q.strip():
        q = search_q.strip().lower()
        filtered = filtered[
            filtered["ID"].str.lower().str.contains(q)
            | filtered["Name"].str.lower().str.contains(q)
            | filtered["Company"].str.lower().str.contains(q)
            | filtered["Note"].str.lower().str.contains(q)
        ]

    display_cols = [
        "ID",
        "Name",
        "Company",
        "Status",
        "Priority",
        "Score",
        "Last Contact",
        "Saved Follow-up",
        "Proposed Follow-up",
        "Follow-up Status",
        "Duplicate Status",
    ]
    st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)

    st.markdown('<div class="lf-section-title">Inspect Lead & AI Analysis</div>', unsafe_allow_html=True)
    if filtered.empty:
        st.info("No leads match the current filters.")
    else:
        lead_choices = filtered["ID"].tolist()
        selected_id = st.selectbox(
            "Select Lead ID to inspect",
            lead_choices,
            format_func=lambda lid: f"{lid} — {next(l['name'] for l in leads if l['id'] == lid)}",
            key="dash_inspect_id",
        )
        selected_lead = next(l for l in leads if l["id"] == selected_id)
        _render_lead_detail_card(selected_lead, checks, ai_results, key_prefix="dash")


def render_all_leads_page(leads: list[dict[str, Any]], checks: dict[str, Any]) -> None:
    """Render All Leads directory with filters and detailed inspection."""
    st.markdown('<div class="lf-section-title">All Leads Directory</div>', unsafe_allow_html=True)
    df = _build_leads_dataframe(leads, checks)
    ai_results = st.session_state.get("ai_results", {})

    c1, c2, c3, c4 = st.columns([1.5, 1.0, 1.0, 1.0])
    with c1:
        q = st.text_input("Search", placeholder="Filter by ID, name, company, note...", key="all_search")
    with c2:
        p_sel = st.multiselect("Priority", ["High", "Medium", "Low"], default=["High", "Medium", "Low"], key="all_prio")
    with c3:
        s_opts = sorted(df["Status"].unique().tolist())
        s_sel = st.multiselect("Pipeline Status", s_opts, default=s_opts, key="all_status")
    with c4:
        d_sel = st.selectbox("Duplicate Filter", ["All", "Duplicates Only", "Unique Only"], key="all_dup")

    filtered = df[df["Priority"].isin(p_sel) & df["Status"].isin(s_sel)]
    if d_sel == "Duplicates Only":
        filtered = filtered[filtered["Is Duplicate"]]
    elif d_sel == "Unique Only":
        filtered = filtered[~filtered["Is Duplicate"]]
    if q.strip():
        ql = q.strip().lower()
        filtered = filtered[
            filtered["ID"].str.lower().str.contains(ql)
            | filtered["Name"].str.lower().str.contains(ql)
            | filtered["Company"].str.lower().str.contains(ql)
            | filtered["Note"].str.lower().str.contains(ql)
        ]

    st.caption(f"Showing {len(filtered)} of {len(leads)} leads.")
    for lid in filtered["ID"].tolist():
        lead = next(l for l in leads if l["id"] == lid)
        _render_lead_detail_card(lead, checks, ai_results, key_prefix="all")


def render_ai_assistant_page(leads: list[dict[str, Any]], checks: dict[str, Any]) -> None:
    """Render Gemini AI Lead Assistant page with structured analysis and safe fallbacks."""
    st.markdown('<div class="lf-section-title">Gemini AI Lead Assistant</div>', unsafe_allow_html=True)
    api_key = _get_effective_api_key()
    model_name = st.session_state.get("selected_model", DEFAULT_GEMINI_MODEL)

    col_info, col_btn = st.columns([2.5, 1.2])
    with col_info:
        if api_key:
            st.success(f"Gemini API key detected. Active model: `{model_name}`.")
        else:
            st.warning(
                "No `GEMINI_API_KEY` detected. Add it to `.env` or Settings to run live AI analysis. "
                "All deterministic CRM checks continue to work normally."
            )
    with col_btn:
        if st.button("Analyze All Leads with Gemini", type="primary", use_container_width=True, key="ai_analyze_all"):
            batch = analyze_all_leads_with_gemini(
                leads=leads,
                api_key=api_key,
                model_name=model_name,
            )
            st.session_state["ai_results"] = batch.get("results", {})
            st.session_state["ai_batch_status"] = batch
            append_activity_log(
                action="Gemini AI Batch Lead Analysis",
                details=(
                    f"Analyzed {batch['analyzed_count']}/{len(leads)} leads using {model_name}."
                    if batch["overall_ok"]
                    else (batch.get("error_message") or "AI batch analysis failed")
                ),
                outcome="Success" if batch["overall_ok"] else f"Error ({batch['status']})",
                actor="Gemini AI",
            )
            st.rerun()

    render_ai_status_banner()

    ai_results = st.session_state.get("ai_results", {})
    priorities = checks["priorities"]

    for lead in leads:
        lid = lead["id"]
        prio = priorities[lid]
        ai_res = ai_results.get(lid)

        with st.container():
            st.markdown(
                f"""
                <div class="lf-card">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <strong>{_esc(lid)} · {_esc(lead['name'])} ({_esc(lead['company'])})</strong>
                        <span>{_priority_badge(prio['priority'])}</span>
                    </div>
                    <p style="margin:0.45rem 0; color:#334155;"><strong>Note:</strong> {_esc(lead['note'])}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Deterministic Rule Priority (Non-AI)**")
                st.write(f"- Classification: **{prio['priority']}** ({prio['score']}/100)")
                st.write(f"- Reason: {prio['reason']}")
            with c2:
                st.markdown("**Gemini AI Structured Output**")
                if ai_res is None:
                    st.caption("Not analyzed yet. Click 'Analyze All Leads with Gemini' or analyze individually.")
                    if st.button(f"Analyze {lid}", key=f"ai_page_single_{lid}"):
                        single = analyze_lead_with_gemini(lead, api_key=api_key, model_name=model_name)
                        st.session_state["ai_results"][lid] = single
                        append_activity_log(
                            action=f"Gemini AI Single-Lead Analysis ({lid})",
                            details=single.get("summary") if single["ok"] else (single.get("error_message") or "Error"),
                            outcome="Success" if single["ok"] else f"Error ({single['status']})",
                            actor="Gemini AI",
                        )
                        st.rerun()
                elif ai_res["ok"]:
                    st.write(f"- **Summary:** {ai_res['summary']}")
                    st.write(f"- **Buying Intent:** `{ai_res['buying_intent']}`")
                    st.write(f"- **Recommended Next Action:** {ai_res['recommended_next_action']}")
                else:
                    st.error(ai_res["error_message"])
            st.markdown("---")


def render_duplicate_detection_page(leads: list[dict[str, Any]], checks: dict[str, Any]) -> None:
    """Render Duplicate Detection review center with zero auto-merge/auto-delete."""
    st.markdown('<div class="lf-section-title">Duplicate Detection & Human Review</div>', unsafe_allow_html=True)
    dup_report = checks["duplicates"]

    m1, m2, m3 = st.columns(3)
    m1.metric("Duplicate Groups Flagged", dup_report["total_groups"])
    m2.metric("Records Flagged", dup_report["total_flagged"])
    m3.metric("Auto-Merges / Deletions", "0 (Disabled by Safety Policy)")

    st.info(
        "Safety Policy: LeadFlow AI matches normalized email addresses and phone numbers "
        "(handling spaces, formatting, and country codes without false matches). "
        "It NEVER silently deletes or merges records."
    )

    if not dup_report["duplicate_groups"]:
        st.success("No duplicate leads detected.")
        return

    for group in dup_report["duplicate_groups"]:
        gid = group["group_id"]
        matched_str = ", ".join(f"{f.title()} ({group['match_values'][f]})" for f in group["matched_fields"])
        st.markdown(
            f"""
            <div class="lf-card">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <h4 style="margin:0; color:#5B21B6;">{gid}: Potential Duplicate — {_esc(', '.join(group['lead_ids']))}</h4>
                    <span class="lf-badge badge-dup">Matched: {_esc(matched_str)}</span>
                </div>
                <p style="margin:0.6rem 0 0.3rem 0;"><strong>Why Flagged:</strong> {_esc(group['explanation'])}</p>
                <p style="margin:0;"><strong>Recommendation:</strong> {_esc(group['recommendation'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        cols = st.columns(len(group["records"]))
        for idx, rec in enumerate(group["records"]):
            with cols[idx]:
                st.markdown(f"**{rec['id']} — {rec['name']}**")
                st.json(rec)

        b1, b2 = st.columns(2)
        with b1:
            if st.button(f"Log Decision: Reviewed & Keep Both ({gid})", key=f"dup_keep_{gid}"):
                append_activity_log(
                    action=f"Duplicate Review Decision ({gid})",
                    details=f"Human reviewer inspected {', '.join(group['lead_ids'])} and chose to retain both records.",
                    outcome="Logged (No records deleted)",
                    actor="Sales User (Reviewed)",
                )
                st.success(f"Logged review decision for {gid}. Both records preserved.")
        with b2:
            if st.button(f"Flag {gid} for Manual CRM Merge Queue", key=f"dup_merge_{gid}"):
                append_activity_log(
                    action=f"Duplicate Escalation ({gid})",
                    details=f"Flagged {', '.join(group['lead_ids'])} for manual merge review in primary CRM.",
                    outcome="Queued for Human Merge",
                    actor="Sales User (Reviewed)",
                )
                st.info(f"Queued {gid} for manual CRM merge. Records remain untouched locally.")


def render_followup_reminders_page(leads: list[dict[str, Any]], checks: dict[str, Any]) -> None:
    """Render Follow-up Reminders separating saved dates from proposed dates."""
    st.markdown('<div class="lf-section-title">Follow-up Reminders & Human Approval</div>', unsafe_allow_html=True)
    st.caption(
        f"Evaluation date: {REFERENCE_DATE.strftime('%d %B %Y')}. "
        "Existing saved dates are never overwritten without explicit human approval."
    )

    followups = checks["followups"]
    priorities = checks["priorities"]

    overdue_leads = [l for l in leads if followups[l["id"]]["followup_status"] == "Overdue"]
    missing_leads = [l for l in leads if followups[l["id"]]["followup_status"] == "Missing"]
    scheduled_leads = [
        l for l in leads if followups[l["id"]]["followup_status"] in {"Due Today", "Scheduled"}
    ]

    st.markdown("### 1. Overdue Follow-ups")
    if not overdue_leads:
        st.success("No overdue follow-ups.")
    for lead in overdue_leads:
        lid = lead["id"]
        fu = followups[lid]
        prio = priorities[lid]
        st.markdown(
            f"""
            <div class="lf-card" style="border-left: 4px solid #DC2626;">
                <div style="display:flex; justify-content:space-between;">
                    <strong>{_esc(lid)} · {_esc(lead['name'])} ({_esc(lead['company'])})</strong>
                    <span>{_priority_badge(prio['priority'])}{_followup_badge('Overdue')}</span>
                </div>
                <p style="margin:0.45rem 0;">
                    <strong>Saved Date:</strong> <code>{_esc(fu['saved_followup'])}</code> ({fu['days_overdue']} day(s) overdue) &nbsp;|&nbsp;
                    <strong>Proposed Recovery Date:</strong> <code>{_esc(fu['proposed_followup'])}</code>
                </p>
                <p style="margin:0;"><strong>Recommended Action:</strong> {_esc(fu['recommended_action'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_followup_approval_widget(lead, fu, key_prefix="fu_overdue")

    st.markdown("### 2. Missing Follow-up Dates (Proposed by Business Rules)")
    if not missing_leads:
        st.success("All leads have saved follow-up dates.")
    for lead in missing_leads:
        lid = lead["id"]
        fu = followups[lid]
        prio = priorities[lid]
        st.markdown(
            f"""
            <div class="lf-card" style="border-left: 4px solid #D97706;">
                <div style="display:flex; justify-content:space-between;">
                    <strong>{_esc(lid)} · {_esc(lead['name'])} ({_esc(lead['company'])})</strong>
                    <span>{_priority_badge(prio['priority'])}{_followup_badge('Missing')}</span>
                </div>
                <p style="margin:0.45rem 0;">
                    <strong>Saved Date:</strong> <code>Not set</code> &nbsp;|&nbsp;
                    <strong>Proposed Date:</strong> <code>{_esc(fu['proposed_followup'])}</code>
                </p>
                <p style="margin:0;"><strong>Recommended Action:</strong> {_esc(fu['recommended_action'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_followup_approval_widget(lead, fu, key_prefix="fu_missing")

    st.markdown("### 3. Scheduled & Due Today (Preserved)")
    if not scheduled_leads:
        st.info("No upcoming scheduled follow-ups.")
    for lead in scheduled_leads:
        lid = lead["id"]
        fu = followups[lid]
        prio = priorities[lid]
        st.markdown(
            f"""
            <div class="lf-card" style="border-left: 4px solid #059669;">
                <div style="display:flex; justify-content:space-between;">
                    <strong>{_esc(lid)} · {_esc(lead['name'])} ({_esc(lead['company'])})</strong>
                    <span>{_priority_badge(prio['priority'])}{_followup_badge(fu['followup_status'])}</span>
                </div>
                <p style="margin:0.45rem 0;">
                    <strong>Saved Date:</strong> <code>{_esc(fu['saved_followup'])}</code> &nbsp;|&nbsp;
                    <strong>Proposed Date:</strong> <code>None (Saved date preserved)</code>
                </p>
                <p style="margin:0;"><strong>Recommended Action:</strong> {_esc(fu['recommended_action'])}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.expander(f"Manually Reschedule {lid} (Requires Explicit Approval)"):
            _render_followup_approval_widget(lead, fu, key_prefix="fu_sched")


def render_activity_log_page() -> None:
    """Render persisted activity log with export and filtering."""
    st.markdown('<div class="lf-section-title">CRM Activity Log</div>', unsafe_allow_html=True)
    entries = load_activity_log()

    if not entries:
        st.info("No activity logged yet. Click **Run CRM Checks** or approve a follow-up update to create entries.")
        return

    df_log = pd.DataFrame(entries)
    display_cols = [c for c in ["timestamp", "actor", "action", "outcome", "details"] if c in df_log.columns]

    col_dl, col_clr = st.columns([3, 1])
    with col_dl:
        st.download_button(
            "Download Activity Log (JSON)",
            data=json.dumps(entries, indent=2),
            file_name="leadflow_activity_log.json",
            mime="application/json",
        )
    with col_clr:
        if st.button("Clear Activity Log", key="clear_log_btn"):
            clear_activity_log()
            st.success("Activity log cleared.")
            st.rerun()

    st.dataframe(df_log[display_cols], use_container_width=True, hide_index=True)


def render_settings_page(leads: list[dict[str, Any]]) -> None:
    """Render Settings page for Gemini API config, model choice, and data safety."""
    st.markdown('<div class="lf-section-title">Application Settings & Safety Controls</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Gemini API Configuration")
        env_key_present = get_configured_api_key() is not None
        st.write(f"- `.env` / Environment `GEMINI_API_KEY`: **{'Detected' if env_key_present else 'Not Set'}**")

        session_key = st.text_input(
            "Session-Only Gemini API Key (optional override, never saved to disk)",
            value=st.session_state.get("session_api_key", ""),
            type="password",
            key="settings_api_key_input",
        )
        st.session_state["session_api_key"] = session_key

        current_model = st.session_state.get("selected_model", DEFAULT_GEMINI_MODEL)
        model_idx = (
            SUPPORTED_GEMINI_MODELS.index(current_model)
            if current_model in SUPPORTED_GEMINI_MODELS
            else 0
        )
        chosen_model = st.selectbox("Gemini Model", SUPPORTED_GEMINI_MODELS, index=model_idx, key="settings_model_sel")
        st.session_state["selected_model"] = chosen_model

        if st.button("Test Gemini Connection (Lead L-101)", key="settings_test_gemini"):
            test_res = analyze_lead_with_gemini(
                lead=leads[0],
                api_key=_get_effective_api_key(),
                model_name=chosen_model,
            )
            if test_res["ok"]:
                st.success(f"Connected to `{chosen_model}` successfully! Intent: {test_res['buying_intent']}")
            else:
                st.error(test_res["error_message"])

    with col2:
        st.markdown("#### Evaluation Rules & Data Safety")
        st.write(f"- **Fixed Evaluation Date:** `{REFERENCE_DATE.isoformat()}` (4 December 2026)")
        st.write("- **Auto-Send Emails:** Disabled (Recommendations only)")
        st.write("- **Auto-Merge / Delete Duplicates:** Disabled (Human review required)")
        st.write("- **Overwrite Saved Follow-ups:** Blocked unless explicitly approved")
        st.write("- **Local Persistence:** `data/leads.json` & `data/activity_log.json`")

        st.markdown("---")
        st.markdown("#### Reset Sample Dataset")
        st.caption("Restores `data/leads.json` back to the 5 original assignment sample leads.")
        confirm_reset = st.checkbox("Confirm reset to assignment sample leads", key="settings_confirm_reset")
        if st.button("Reset Sample Data", key="settings_reset_btn"):
            if not confirm_reset:
                st.warning("Check the confirmation box first to reset sample data.")
            else:
                reset_to_sample_leads()
                st.session_state["ai_results"] = {}
                st.session_state["ai_batch_status"] = None
                append_activity_log(
                    action="Reset Sample Data",
                    details="Restored data/leads.json to the five canonical assignment sample leads.",
                    outcome="Restored",
                    actor="Sales User (Confirmed)",
                )
                st.success("Sample leads restored to assignment defaults.")
                st.rerun()


def main() -> None:
    """Application entrypoint."""
    _init_session_state()
    leads = load_leads()
    checks = _compute_rule_checks(leads)

    selected_page = render_sidebar(leads, checks)
    render_top_banner(leads)

    if selected_page == "Dashboard":
        render_dashboard_page(leads, checks)
    elif selected_page == "All Leads":
        render_all_leads_page(leads, checks)
    elif selected_page == "AI Lead Assistant":
        render_ai_assistant_page(leads, checks)
    elif selected_page == "Duplicate Detection":
        render_duplicate_detection_page(leads, checks)
    elif selected_page == "Follow-up Reminders":
        render_followup_reminders_page(leads, checks)
    elif selected_page == "Activity Log":
        render_activity_log_page()
    elif selected_page == "Settings":
        render_settings_page(leads)


if __name__ == "__main__":
    main()
