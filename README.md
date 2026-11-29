# Nanba AI — Student Wellbeing & Safety Platform

Nanba AI is an AI-assisted student wellbeing companion and safety support MVP designed for college campuses. It provides compassionate listening, deterministic crisis-risk detection, safety-mode guidance, trusted contact networks, student grievance reporting, and human counselor triage queues.

> **CRITICAL CLINICAL & SAFETY NOTICE:**
> Nanba AI is **NOT** a doctor, psychiatrist, licensed therapist, or emergency dispatch service. It is **NOT** clinically validated, is not certified as medical software, and **CANNOT** guarantee the prevention of suicide or self-harm. All outputs must be reviewed with qualified mental health professionals and campus authorities before any live pilot deployment.

---

## 1. Safety Architecture & Core Principles

- **Non-Medical AI Companion:** The system introduces itself clearly as an AI companion, does not diagnose mental disorders, and never claims to replace professional human care.
- **Deterministic Crisis Routing:** Safety decisions and crisis routing are handled by conservative deterministic logic and safety policies **before** any LLM generation occurs. The LLM is never permitted to independently determine emergency action.
- **Critical Path Bypass (Level 3):** When critical intent, plans, or active attempts are detected, normal LLM generation is completely bypassed. A full-screen crisis modal is engaged, offering direct emergency helplines (Tele-MANAS `14416`, Emergency `112`), trusted contacts, and dispatching an incident to the counselor queue.
- **Anti-Dependency & Privacy Safeguards:** Prohibits romantic language, emotional exclusivity ("only I understand you"), secrecy promises, passive surveillance (no cameras, drones, or hidden monitoring), or permanent risk labeling.
- **Time-Bound Risk Incidents:** Risk events store event-specific details, reason codes, action taken, and human review status. Users are never permanently labeled with static tags.

---

## 2. Risk Level Taxonomy

| Level | Classification | Examples | Deterministic Action |
|---|---|---|---|
| **0** | **Normal** | Exam anxiety, daily stress, sadness, loneliness | Supportive conversation, practical steps, optional mood check-in. |
| **1** | **Distressed** | Hopelessness, emptiness, "cannot handle this" | Empathetic validation, grounding exercise (4-4-4 breathing), offer trusted contact & counselor. |
| **2** | **High Concern** | "Want to disappear", no point in living, self-harm references | Halts free conversation, presents 4 direct safety questions, logs `RiskEvent`, offers helplines & counselor alert. |
| **3** | **Critical** | Active plan, current attempt, means, "doing it now" (EN/Tamil/Tanglish) | **Bypasses LLM completely**. Triggers full-screen crisis mode, creates `RiskEvent` & `Escalation`, displays Tele-MANAS `14416` and `112`. |

---

## 3. Technology Stack

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy ORM, SQLite (`nanba.db`), Pydantic v2, Python-Jose (JWT), Groq API (`llama-3.3-70b-versatile`).
- **Frontend:** React 19, Vite, Vanilla CSS design system with glassmorphic cards and accessible emergency actions.
- **Testing:** Python `unittest` suite with in-memory `StaticPool` database coverage for all 18 safety scenarios.

---

## 4. Setup & Installation

### Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### Backend Setup
1. Clone or navigate to the project directory:
   ```bash
   cd "c:\Users\SURYA P\nanba_AI"
   ```
2. Create and activate a virtual environment (optional but recommended):
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   ```
3. Install backend dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Set up environment variables:
   Copy `.env.example` to `.env` and fill in your Groq API key:
   ```env
   GROQ_API_KEY="your-groq-api-key"
   GROQ_MODEL="llama-3.3-70b-versatile"
   JWT_SECRET="your-secure-jwt-secret-key"
   JWT_ALGORITHM="HS256"
   ```

### Frontend Setup
1. Navigate to the frontend folder:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```

---

## 5. Running the Application

### 1. Start the Backend API
From the root directory (`nanba_AI`):
```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8001
```
- API Base URL: `http://127.0.0.1:8001`
- Interactive OpenAPI Docs: `http://127.0.0.1:8001/docs`

### 2. Start the Frontend
From the `frontend` directory:
```bash
npm run dev
```
- Frontend UI: `http://localhost:5173`

---

## 6. Running Automated Tests

Run the full 18-scenario safety and authorization test suite:
```bash
python -m unittest tests/test_nanba_safety.py
```

Test coverage includes:
1. Phone OTP request & single-use verification
2. JWT-protected route authorization
3. Normal conversational chat
4. Level 1 distress handling & grounding
5. Level 2 high-concern safety questions & risk logging
6. Level 3 critical intent detection
7. Critical path LLM bypass validation
8. Trusted contact ownership & IDOR protection
9. Complaint submission privacy
10. Multi-tenant complaint access isolation
11. Counselor queue visibility & case triage
12. Admin role access permissions
13. Sliding-window rate limiting
14. LLM timeout & network fallback
15. Database transaction safety
16. Prompt injection resistance
17. Anti-dependency and secrecy filter
18. Tamil & Tanglish crisis expression triggers

---

## 7. Key API Endpoints

### Authentication & Consent
- `POST /auth/otp` — Request 6-digit phone OTP (rate-limited).
- `POST /auth/verify` — Verify OTP and receive JWT access token.
- `GET /auth/me` — Authenticated student profile.
- `POST /auth/consent` — Explicit consent record for AI disclosure and alerts.

### Chat & Safety
- `POST /chat` — Main message pipeline with deterministic pre-LLM risk detection.
- `GET /chat/{id}/history` — Retrieve session history.
- `GET /safety/resources` — List standard national and campus crisis helplines.
- `GET /safety/disclosure` — Non-medical disclosure and data boundaries.
- `POST /safety/affirm-safe` — Student safety confirmation exit workflow.

### Trusted Contacts
- `GET /trusted-contacts` — List student's verified contacts.
- `POST /trusted-contacts` — Add trusted contact.
- `PATCH /trusted-contacts/{id}` — Update contact.
- `DELETE /trusted-contacts/{id}` — Remove contact.
- `POST /support-requests` — Request check-in outreach to a trusted contact.

### Student Grievance Desk
- `POST /complaints` — Submit confidential grievance with optional immediate danger flag.
- `GET /complaints/my` — View student's submissions and ticket statuses.
- `GET /complaints/{id}` — View complaint details (restricted to owner or staff).

### Counselor & Staff Queue
- `GET /staff/queue` — Triage overview (pending escalations, risk events, open grievances).
- `GET /staff/risk-events` — View time-bound safety incidents with masked student contact numbers.
- `POST /staff/risk-events/{id}/acknowledge` — Counselor acknowledges incident receipt.
- `POST /staff/risk-events/{id}/resolve` — Counselor marks resolved with documented outcome notes.

---

## 8. Privacy, Data Retention & Limitations

- **No Surveillance:** No camera access, biometric tracking, or emotion recognition.
- **Private Grievances:** Complaints default to confidential and student identities are protected.
- **Masked Numbers:** Phone numbers are masked (e.g. `******3210`) in staff monitoring lists.
- **Pilot Limitations:** Designed for controlled institutional pilots under direct supervision of trained student welfare personnel. In multi-server production environments, the in-memory OTP store and rate limiter should be backed by Redis.
