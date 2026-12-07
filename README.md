# LeadFlow AI

An AI-powered CRM workflow automation assistant built with Python, Streamlit, Pandas, Plotly, and the Google Gen AI SDK (`google-genai`). LeadFlow AI helps a small sales team prioritize leads transparently, detect duplicate contacts safely, track overdue and missing follow-ups, generate structured Gemini AI note insights, and maintain an auditable local activity log—while keeping human approval mandatory for sensitive CRM actions.

---

## Key Features

1. **Deterministic Lead Prioritization (`modules/priority.py`)**
   - Classifies leads as **High**, **Medium**, or **Low** priority using transparent, rule-based scoring (`0–100`).
   - Evaluates pipeline status, decision-maker involvement, explicit buying intent (demo, pricing, recurring volume/sessions), near-term deadlines vs. deferred timelines, follow-up urgency, and engagement recency.
   - Displays a clear human-readable reason and expandable factor-by-factor point breakdown for every lead.
   - Strictly separated from AI-generated buying intent.

2. **Normalized Duplicate Detection (`modules/duplicate_detector.py`)**
   - Normalizes email addresses (whitespace, casing) and phone numbers (spaces, punctuation, `00`/trunk prefixes, explicit country codes) without generating false matches across different country codes.
   - Flags duplicate records (`L-104` and `L-105`), explains exact matching fields (`email` and `phone`), and provides a human-review recommendation.
   - **Safety policy:** Never automatically merges, deletes, or alters duplicate records.

3. **Follow-up Management & Approval Guard (`modules/followup.py`, `modules/data_manager.py`)**
   - Evaluates all follow-up dates against the fixed assignment evaluation date: **4 December 2026**.
   - Flags overdue follow-ups (`L-101`, due `2026-12-02`, 2 days overdue).
   - Recommends sensible proposed dates and next actions for leads missing a follow-up date (e.g., confirming studio availability with Mira `L-102` and sharing the portfolio with Riya `L-103`).
   - Displays **Saved Follow-up** separately from **Proposed Follow-up** and blocks overwriting any existing date unless the user explicitly approves it in the UI.

4. **Gemini AI Lead Assistant (`modules/ai_assistant.py`)**
   - Uses the official `google-genai` Python SDK (`gemini-2.5-flash` by default) and reads `GEMINI_API_KEY` from environment variables / `.env`.
   - Requests Pydantic-validated structured JSON output for each lead:
     1. Concise 1–2 line summary grounded strictly in the lead note
     2. Buying intent (`High`, `Medium`, or `Low`)
     3. One practical recommended next action
   - Gracefully handles missing API keys, HTTP 429 rate limits/quota exhaustion, invalid keys, network timeouts, and malformed responses—keeping all rule-based CRM checks 100% operational when AI is unavailable.

5. **Interactive SaaS Dashboard (`app.py`)**
   - Navy/blue and white executive UI with **Sidebar Navigation**:
     - `Dashboard`
     - `All Leads`
     - `AI Lead Assistant`
     - `Duplicate Detection`
     - `Follow-up Reminders`
     - `Activity Log`
     - `Settings`
   - KPI summary cards (`Total Leads`, `High Priority`, `Overdue Follow-ups`, `Potential Duplicates`), Plotly priority distribution chart, searchable/filterable lead table, prominent **Run CRM Checks** button, and explicit approval controls.

6. **Persistent Activity Log (`modules/activity_log.py`)**
   - Records timestamps, actors, action descriptions, and outcomes in `data/activity_log.json` for CRM check runs, AI analysis runs, duplicate review decisions, and human-approved follow-up updates.

---

## Architecture

```text
LeadFlow-AI/
├── app.py                        # Streamlit multi-view dashboard & human approval UI
├── requirements.txt              # Python dependencies
├── .env.example                  # Template environment configuration (no real secrets)
├── .gitignore                    # Excludes .env, .venv, caches, and runtime logs
├── README.md                     # Setup, architecture, business rules, and testing guide
├── DEMO_SCRIPT.md                # 2–3 minute presentation script & design rationale
├── .streamlit/
│   └── config.toml               # Enforces high-contrast light navy/blue SaaS theme
├── data/
│   ├── leads.json                # 5 canonical sample leads (local JSON persistence)
│   └── activity_log.json         # Created at runtime to persist audit log entries
├── modules/
│   ├── __init__.py
│   ├── data_manager.py           # JSON load/save, reference date, approval-guarded updates
│   ├── priority.py               # Deterministic rule-based scoring & reasons
│   ├── duplicate_detector.py     # Email/phone normalization & non-destructive duplicate flagging
│   ├── followup.py               # Overdue detection & separate proposed follow-up generation
│   ├── ai_assistant.py           # Official google-genai structured JSON client & error handling
│   └── activity_log.py           # Local JSON audit logging
└── tests/
    └── test_crm.py               # Automated pytest suite (mocked Gemini API, no live key needed)
```

### Design Principle: Rules vs. AI Separation
- **Normal Python Code** handles deterministic calculations: date comparisons against `2026-12-04`, email/phone normalization, duplicate matching, priority score math, and approval guards.
- **Gemini AI** is used only where natural-language understanding adds value—summarizing free-text sales notes, estimating buying intent, and suggesting a practical next action.

---

## Technology Stack

- **Language:** Python 3.11+ (tested on Python 3.12.2)
- **Web Dashboard:** Streamlit
- **Data & Visualization:** Pandas, Plotly
- **AI SDK:** Google Gen AI SDK (`google-genai`), Pydantic v2
- **Configuration & Persistence:** `python-dotenv`, local JSON files (`data/leads.json`, `data/activity_log.json`)
- **Testing:** `pytest` (with `unittest.mock` for Gemini API tests)

---

## Sample Data & Evaluation Date

- **Fixed Evaluation Date:** `2026-12-04` (4 December 2026)

| ID | Lead | Company | Status | Last Contact | Saved Follow-up | Key Signals |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `L-101` | Kabir Shah | BrightPath Consulting | Qualified | 2026-12-01 | `2026-12-02` | Demo by Mon 7 Dec, decision-maker joining (**Overdue**, **High** priority) |
| `L-102` | Mira Joshi | EchoWorks | New | 2026-12-04 | Not set | 4 studio sessions next week, asked availability (**Missing follow-up**) |
| `L-103` | Riya Shah | Northstar Media | Contacted | 2026-11-20 | Not set | Exploring next quarter, asked portfolio (**Low** priority, **Missing follow-up**) |
| `L-104` | Aarav Mehta | PixelNest Studio | New | 2026-12-03 | `2026-12-05` | 20+ episodes/month, pricing, `aarav@pixelnest.in`, `+91 98765 43210` (**High**, **Duplicate** w/ L-105) |
| `L-105` | Aarav Mehta | PixelNest Studio | New | 2026-12-04 | Not set | Submitted form again, same email & phone (**Duplicate** w/ L-104) |

---

## Setup & Running Locally (Windows PowerShell)

### 1. Navigate to the project directory
```powershell
cd "C:\Users\AJAY GAUR\.gemini\antigravity\scratch\LeadFlow-AI"
```

### 2. Create and activate a virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
*(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first, or call `.\.venv\Scripts\python.exe` directly.)*

### 3. Install dependencies
```powershell
python -m pip install -r requirements.txt
```

### 4. Configure the Gemini API Key (Optional for Rule-Based Checks)
Copy `.env.example` to `.env` and add your Google AI Studio API key:
```powershell
Copy-Item .env.example .env
```
Edit `.env`:
```env
GEMINI_API_KEY=your_actual_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
```
- **Security:** `.env` is listed in `.gitignore` so API keys are never committed to Git.
- **No-Key Mode:** If `GEMINI_API_KEY` is not set, LeadFlow AI clearly notifies you and runs all rule-based CRM checks (priority scoring, duplicate detection, follow-up reminders, approvals, and activity logging) normally.

### 5. Launch the Streamlit Application
```powershell
streamlit run app.py
```
Then open the local URL printed in the terminal (typically `http://localhost:8501`).

---

## Running Automated Tests

All tests mock external Gemini API calls so they run deterministically without requiring a live API key:

```powershell
python -m pytest -v
```

### Verified Test Coverage (`tests/test_crm.py`)
9 automated test cases covering:
1. Duplicate detection flagging `L-104` and `L-105` with exact matching fields (`email`, `phone`) without deleting records.
2. Email and phone normalization across spacing, casing, punctuation, and country codes (`+91` vs `+1` non-false-match verification).
3. Overdue follow-up detection for `L-101` against `2026-12-04`.
4. Missing follow-up recommendations for `L-102` (availability confirmation) and `L-103` (portfolio sharing).
5. Follow-up date boundary conditions (`2026-12-03` overdue, `2026-12-04` due today, `2026-12-05` scheduled).
6. Preservation of existing follow-up dates and `PermissionError` guard when `approved=False`.
7. Low priority / urgency classification for `L-103` vs. higher-urgency leads (`L-101`, `L-104`, `L-102`).
8. Gemini API resilience under missing API key, HTTP 429 rate-limit/quota exhaustion, malformed JSON, and valid structured responses without disrupting rule-based checks.
9. Local JSON activity log persistence.

---

## Business Rules

### 1. Deterministic Lead Priority (`modules/priority.py`)
Each lead receives a transparent score from `0` to `100` (`High >= 60`, `Medium 30–59`, `Low < 30`) using explicit point rules:
- **Pipeline Status:** `Qualified` (+15), `Contacted` (+10), `New` (+5)
- **Decision-Maker Involvement:** +10 when notes reference a decision-maker (`decision-maker`, `CEO`, `founder`, etc.)
- **Explicit Commercial Ask & Scope:** +20 for demo/pricing/quote/proposal requests; +15 to +20 for concrete scope (`20+`, `episodes`, `per month`, `sessions`, `needs a studio`, `availability`); +15 for repeat inbound submissions; -5 for early exploration (`exploring`, `portfolio`)
- **Timeline Urgency:** +20 for near-term deadlines (`by monday`, `7 dec`, `next week`, `today`, `asap`); -10 for deferred timelines (`next quarter`, `next year`)
- **Follow-up & Recency:** +15 if follow-up is overdue, +10 if due within 2 days; +10 if contacted within 0–2 days, +5 within 3–7 days, -5 if stale (`>= 14` days)

### 2. Duplicate Detection (`modules/duplicate_detector.py`)
- **Emails:** Trimmed and lowercased (`AARAV@PixelNest.in` -> `aarav@pixelnest.in`); invalid or empty strings return `None` so missing values never match.
- **Phones:** Formatting characters stripped, `00` converted to `+`, explicit country codes preserved (`+1...` never matches `+91...`), and 10-digit/trunk-`0` local numbers normalized with default country code `+91`.
- **Non-Destructive Policy:** Matching records (`L-104` and `L-105`) are grouped and flagged with exact matching fields (`email`, `phone`) and a human-review recommendation. Records are never auto-deleted or auto-merged.

### 3. Follow-up Date Rules (`modules/followup.py`)
- Evaluated strictly against `2026-12-04`:
  - `next_followup < 2026-12-04` -> **Overdue** (`L-101` is 2 days overdue; recovery date `2026-12-04` proposed separately)
  - `next_followup == 2026-12-04` -> **Due Today**
  - `next_followup > 2026-12-04` -> **Scheduled** (`L-104` preserved on `2026-12-05`)
  - `next_followup is None` -> **Missing** (proposes `2026-12-04` for urgent availability `L-102`, `2026-12-07` for portfolio/next-quarter `L-103`, `2026-12-05` after duplicate check for `L-105`)

---

## Error Handling & Graceful Degradation

- **Missing `GEMINI_API_KEY`:** Returns `status="missing_api_key"` with clear setup instructions; all rule-based checks continue working normally.
- **Rate Limits & Quotas (`HTTP 429` / `RESOURCE_EXHAUSTED`):** Halts remaining batch API calls immediately to avoid request spam and displays an actionable notice while preserving deterministic CRM outputs.
- **Authentication Errors (`401` / `403`):** Reports invalid key status cleanly without exposing or logging the secret key.
- **Network / Timeout & Malformed AI Output:** Catches transport failures and Pydantic/JSON validation errors (`status="network_error"` / `"invalid_response"`) cleanly—never fabricating fake AI output.
- **Approval Guard:** `update_lead_followup()` raises `PermissionError` unless `approved=True`, and the UI requires an explicit checkbox before overwriting any existing follow-up date.

---

## Safety Decisions & Known Limitations

- **Human-in-the-Loop Policy:** LeadFlow AI never sends emails, never auto-deletes or auto-merges duplicates, and never overwrites a saved follow-up date without explicit user confirmation.
- **Fixed Evaluation Date:** Per assignment instructions, business rules evaluate against `2026-12-04` (`REFERENCE_DATE` in `modules/data_manager.py`) rather than system wall-clock time.
- **Local JSON Storage:** Designed for a lightweight single-team prototype using `data/leads.json` and `data/activity_log.json` rather than a multi-user concurrent database.
- **Rule-Based vs. AI Scope:** Keyword rules in `modules/priority.py` and `modules/followup.py` are intentionally simple and transparent for the sales workflow; Gemini AI complements them for nuanced free-text notes when configured.
