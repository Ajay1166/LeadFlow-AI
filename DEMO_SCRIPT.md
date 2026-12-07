# LeadFlow AI — 2–3 Minute Demo Script & Design Explanation

**Target Duration:** ~2 minutes 45 seconds  
**Setup Before Recording:**
1. Open a PowerShell terminal in `LeadFlow-AI` with `.venv` activated.
2. Start the app with `streamlit run app.py` and keep the browser open on `Dashboard`.
3. Optionally keep one terminal ready to show `python -m pytest -v` (or run with/without `GEMINI_API_KEY` to show graceful fallback).

---

## Presentation Script (With Timestamps)

### `[0:00 – 0:25]` Introduction & Problem Statement
> "Hi! Today I'm presenting **LeadFlow AI**, a mini CRM workflow automation assistant built for a small sales team. In a fast-moving pipeline, leads come in from forms and referrals, follow-ups slip past their due dates, and the same prospect submits the form twice.  
> Instead of handing everything blindly to an LLM, LeadFlow AI combines **deterministic Python rules** for dates, duplicate matching, and scoring with **Google Gemini AI** for understanding unstructured sales notes—and keeps a **human in the loop** for every sensitive CRM update."

### `[0:25 – 0:55]` Dashboard Overview & Running CRM Checks
*(Action: Point to the top KPI cards, Priority Distribution chart, and click **▶ Run CRM Checks**.)*
> "Here on the **Dashboard**, all business logic is evaluated against the assignment date of **4 December 2026**.  
> At a glance, the KPI cards show **5 Total Leads**, **2 High Priority leads**, **1 Overdue follow-up**, and **2 Potential Duplicates**.  
> Clicking **Run CRM Checks** executes our rule engine and—when `GEMINI_API_KEY` is configured—runs structured Gemini analysis on lead notes, logging every check run to our local audit trail. Notice how deterministic rule priority (`High`, `Medium`, `Low` with a transparent 0–100 score breakdown) is kept strictly separate from AI-generated buying intent."

### `[0:55 – 1:25]` Duplicate Detection & Non-Destructive Safety
*(Action: Click **Duplicate Detection** in the sidebar; highlight `L-104` and `L-105`.)*
> "In **Duplicate Detection**, Python normalizes email addresses and phone numbers—handling spaces, formatting, and country codes like `+91` without creating false matches across different country codes.  
> It immediately flags **L-104** and **L-105** for Aarav Mehta at PixelNest Studio because both share the normalized email `aarav@pixelnest.in` and phone `+919876543210`.  
> Crucially, the system **never** auto-deletes or auto-merges records. Instead, it displays both records side by side with a human-review recommendation and lets a team member log their review decision safely."

### `[1:25 – 2:00]` Follow-up Reminders & Human Approval Controls
*(Action: Click **Follow-up Reminders**; show `L-101` Overdue, `L-102`/`L-103` Missing, and `L-104` Scheduled.)*
> "In **Follow-up Reminders**, notice that **Saved Dates** and **Proposed Dates** are strictly separated:
> - **L-101 (Kabir Shah)** had a saved follow-up on **2 December**, so it's flagged **2 days overdue** with an urgent action to confirm his demo before Monday, 7 December with the decision-maker.  
> - **L-102 (Mira Joshi)** has no follow-up set, so the system proposes **4 December** today to confirm studio availability for next week's 4 sessions.  
> - **L-103 (Riya Shah)** is exploring for next quarter and hasn't been contacted since 20 November, so she scores **Low priority** with a proposed follow-up on **7 December** to share the portfolio.  
> - **L-104** stays preserved on **5 December**. To save or change any date, a human must explicitly click **Approve & Save**—and overwriting an existing date requires an extra confirmation checkbox."

*(Action: Approve Mira's `L-102` follow-up date and switch briefly to **Activity Log** to show the timestamped JSON audit entry.)*

### `[2:00 – 2:30]` Gemini AI Lead Assistant & Graceful Error Handling
*(Action: Click **AI Lead Assistant**; show structured Summary, Buying Intent, and Recommended Next Action—or demonstrate the clear fallback banner when no key / rate limit occurs.)*
> "In the **AI Lead Assistant** tab, we use the official `google-genai` SDK (`gemini-2.5-flash`) with a Pydantic `response_schema` to return three validated fields strictly grounded in the lead's note: a 1–2 line summary, buying intent, and one practical next action.  
> If the API key is missing, rate-limited (`429`), or returns malformed JSON, LeadFlow AI shows a clear diagnostic banner and keeps 100% of rule-based CRM checks working without crashing or fabricating fake AI outputs."

### `[2:30 – 2:45]` Closing & Automated Verification
*(Action: Mention `pytest` results in terminal or slide.)*
> "Finally, all core rules, date boundaries, approval guards, phone/email normalization, and mocked Gemini failure paths are verified with **9 passing `pytest` test cases**. Thank you!"

---

## Short Architecture & Business Decisions Summary

- **Why Deterministic Rules + Gemini AI?**  
  Exact date math, email/phone normalization, and priority point weights belong in deterministic Python (`modules/priority.py`, `modules/duplicate_detector.py`, `modules/followup.py`) because they are 100% reproducible, explainable, and zero-latency. Gemini AI (`modules/ai_assistant.py`) is reserved for free-text note comprehension where natural-language reasoning adds genuine value.
- **Why Human-in-the-Loop Guardrails?**  
  Autonomous CRM deletions or unapproved follow-up overwrites cause silent data loss, and unreviewed automated emails risk embarrassing duplicate outreach (such as emailing Aarav twice for `L-104` and `L-105`). Requiring explicit approval in the UI and enforcing `approved=True` in `modules/data_manager.py` ensures data integrity and auditable accountability in `data/activity_log.json`.
