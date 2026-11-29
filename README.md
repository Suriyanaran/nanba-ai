# Nanba AI — Student Wellbeing & Safety Platform

Nanba AI is an AI-assisted student wellbeing companion and safety support platform designed for college campuses. It provides compassionate listening, deterministic crisis-risk detection, safety-mode guidance, trusted contact networks, student grievance reporting, counselor triage queues, daily mood analytics, and a selective 15-guide RAG wellbeing knowledge base.

> **CRITICAL CLINICAL & SAFETY NOTICE:**
> Nanba AI is **NOT** a doctor, psychiatrist, licensed therapist, or emergency dispatch service. It is **NOT** clinically validated, is not certified as medical software, and **CANNOT** guarantee the prevention of suicide or self-harm. All outputs must be reviewed with qualified mental health professionals and campus authorities before any live pilot deployment.

---

## 1. Safety Architecture & Core Principles

- **Non-Medical AI Companion:** The system introduces itself clearly as an AI companion, does not diagnose mental disorders, and never claims to replace professional human care.
- **Deterministic Crisis Routing:** Safety decisions and crisis routing are handled by conservative deterministic logic and safety policies **before** any LLM generation occurs. The LLM is never permitted to independently determine emergency action.
- **Critical Path Bypass (Level 3):** When critical intent, plans, or active attempts are detected, normal LLM generation and RAG retrieval are completely bypassed. A full-screen crisis modal is engaged, offering direct emergency helplines (Tele-MANAS `14416`, Emergency `112`), trusted contacts, and dispatching an incident to the counselor queue.
- **Anti-Dependency & Privacy Safeguards:** Prohibits romantic language, emotional exclusivity ("only I understand you"), secrecy promises, passive surveillance (no cameras, drones, or hidden monitoring), or permanent risk labeling.
- **Time-Bound Risk Incidents & 90-Day TTL:** Risk events store event-specific details, reason codes, action taken, and human review status. In MongoDB Atlas, conversations carry an automatic 90-day TTL index (`expireAfterSeconds=7776000`) ensuring automated privacy purging.

---

## 2. Risk Level Taxonomy

| Level | Classification | Examples | Deterministic Action |
|---|---|---|---|
| **0** | **Normal** | Exam anxiety, daily stress, sadness, loneliness | Supportive conversation, practical steps, selective RAG coping guidance, mood check-in. |
| **1** | **Distressed** | Hopelessness, emptiness, "cannot handle this" | Empathetic validation, grounding exercise (4-4-4 breathing), offer trusted contact & counselor. |
| **2** | **High Concern** | "Want to disappear", no point in living, self-harm references | Halts free conversation, presents 4 direct safety questions, logs `RiskEvent`, alerts counselor queue. |
| **3** | **Critical** | Active plan, current attempt, means, "doing it now" (EN/Tamil/Tanglish) | **Bypasses LLM completely**. Triggers full-screen crisis mode, creates `RiskEvent` & `Escalation`, displays Tele-MANAS `14416` and `112`. |

---

## 3. Technology Stack

- **Backend:** Python 3.12+, FastAPI, SQLAlchemy ORM, PyMongo (Atlas Adapter), SQLite (`nanba.db` local fallback), Pydantic v2, Python-Jose (JWT), Groq API (`llama-3.3-70b-versatile`).
- **RAG & Vector Store:** ChromaDB with 384-dimensional semantic embedding space aligned with `BAAI/bge-small-en-v1.5`, indexing 15 curated campus wellbeing markdown guides.
- **Frontend:** React 19, Vite 8, Recharts for emotional analytics, mobile-first responsive layout with glassmorphic cards and accessible emergency actions.
- **Testing:** Python `pytest` & `unittest` suite with 45 automated tests covering safety scenarios, alerts, migration, and RAG.

---

## 4. Setup & Local Development

### Prerequisites
- Python 3.12+
- Node.js 18+ and npm

### Backend Setup
1. Clone or navigate to the project directory:
   ```bash
   cd "c:\Users\SURYA P\nanba_AI"
   ```
2. Activate your virtual environment:
   ```bash
   .\venv\Scripts\activate
   ```
3. Install backend dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Set up environment variables:
   Copy `.env.example` to `.env` and fill in your values:
   ```env
   GROQ_API_KEY="your-groq-api-key"
   GROQ_MODEL="llama-3.3-70b-versatile"
   JWT_SECRET="your-secure-jwt-secret-key"
   JWT_ALGORITHM="HS256"
   DB_ENGINE="sqlite"
   DATABASE_URL="sqlite:///./nanba.db"
   ```

### Frontend Setup
1. Navigate to the frontend directory:
   ```bash
   cd frontend
   npm install
   ```

---

## 5. Running the Application Locally

### 1. Start Backend API
```bash
uvicorn main:app --reload --host 127.0.0.1 --port 8001
```
- API Base URL: `http://127.0.0.1:8001`
- OpenAPI Swagger Docs: `http://127.0.0.1:8001/docs`

### 2. Start Frontend UI
```bash
cd frontend
npm run dev
```
- Frontend UI: `http://localhost:5173`

---

## 6. Running Automated Tests

Run the full 45-scenario safety, authorization, migration, and RAG test suite:
```bash
pytest tests -v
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
9. Complaint submission privacy & isolation
10. Counselor queue triage & masked numbers
11. Sliding-window rate limiting (20 req/hour/user on `/chat`)
12. LLM timeout & network fallback
13. Database transaction safety
14. Prompt injection resistance
15. Anti-dependency and secrecy filter
16. Tamil & Tanglish crisis expression triggers
17. Dual-engine adapter & MongoDB Atlas migration with 90-day TTL
18. Mood check-in validation & 30-day weekly aggregated trends
19. Selective RAG retrieval & top-3 grounding injection

---

## 7. Key API Endpoints

### Authentication & Consent
- `POST /auth/otp` — Request 6-digit phone OTP (rate-limited).
- `POST /auth/verify` — Verify OTP and receive JWT access token.
- `GET /auth/me` — Authenticated student profile.

### Chat & Safety (Rate Limited: 20 req/hour/user)
- `POST /chat` & `POST /api/chat` — Conversational pipeline with deterministic pre-LLM risk detection.
- `GET /safety/resources` — List standard national and campus crisis helplines.
- `GET /safety/disclosure` — Non-medical disclosure and data boundaries.
- `POST /safety/affirm-safe` — Student safety confirmation exit workflow.

### Mood Check-in & Trends
- `POST /api/mood` — Submit daily check-in (1-5 emoji scale + reflection notes).
- `GET /api/mood/trends/{user_id}` — 30-day weekly aggregated averages (Week 1–4).
- `GET /api/mood/my` — Student's recent check-in timeline.

### Trusted Contacts & Alerts
- `GET /trusted-contacts` — List student's verified contacts.
- `POST /trusted-contacts` — Add trusted contact.
- `POST /support-alerts/preview` — One-click message preview requiring explicit student confirmation.
- `POST /support-alerts/confirm` — Dispatches alert via SMS (mock simulation or Twilio).

### Student Grievance Desk
- `POST /complaints` — Submit confidential grievance with optional immediate danger flag.
- `GET /complaints/my` — View student's submissions and ticket statuses.

### Counselor & Staff Queue
- `GET /staff/queue` — Triage overview (pending escalations, risk events, open grievances).
- `POST /staff/risk-events/{id}/acknowledge` — Counselor acknowledges incident receipt.
- `POST /staff/risk-events/{id}/resolve` — Counselor marks resolved with documented outcome notes.

---

## 8. Production Deployment Guide (December 15 Launch)

Nanba AI is engineered for a cloud-native, zero-cost launch on **Render (Backend)**, **Netlify (Frontend)**, and **MongoDB Atlas (Database)**:

```
                  +---------------------------+
                  |   Netlify (Frontend)      |
                  |   React 19 + Recharts     |
                  +-------------+-------------+
                                | HTTPS API
                                v
                  +---------------------------+
                  |   Render (FastAPI)        |
                  |   Port 8001 / $PORT       |
                  |   Cold Start Resilient    |
                  +------+-------------+------+
                         |             |
           MongoDB Atlas v             v Groq Cloud API
        (M0 Cluster + TTL)        (Llama-3.3-70B)
```

### Step 1: Set Up MongoDB Atlas (Free M0 Tier)
1. Sign in to [MongoDB Atlas](https://www.mongodb.com/atlas).
2. Create a free shared cluster (`M0 Sandbox` in your nearest region, e.g., AWS Mumbai / Singapore).
3. **Database Access:** Create a database user (e.g. `nanba_admin`) and secure password.
4. **Network Access:** Add IP Address `0.0.0.0/0` (Allow access from anywhere, required for dynamic cloud hosts like Render).
5. Click **Connect** → **Drivers** → Copy connection string:
   ```
   mongodb+srv://nanba_admin:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
   ```

### Step 2: Migrate SQLite Data to MongoDB Atlas
From your terminal, run the included migration tool:
```bash
python migrate_to_mongo.py --mongo-uri "mongodb+srv://nanba_admin:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority"
```
*This transfers users, chat sessions, contacts, and audit logs, and automatically sets up the 90-day privacy TTL index on `conversations`.*

### Step 3: Deploy Backend on Render
1. Sign in to [Render](https://render.com) and click **New +** → **Blueprint** (or **Web Service**).
2. Connect your private GitHub repository `nanba-ai`.
3. Render automatically reads `render.yaml`:
   - **Runtime:** Python 3.12
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
4. Set Environment Variables in Render Dashboard:
   - `DB_ENGINE`: `mongo`
   - `MONGODB_URI`: Your MongoDB Atlas URI from Step 1
   - `MONGODB_DB_NAME`: `nanba`
   - `GROQ_API_KEY`: Your Groq API Key
   - `GROQ_MODEL`: `llama-3.3-70b-versatile`
   - `JWT_SECRET`: Random 32+ character string
5. Click **Deploy Web Service**.
   *Render URL will be assigned, e.g.: `https://nanba-ai-backend.onrender.com`.*

### Step 4: Deploy Frontend on Netlify
1. Sign in to [Netlify](https://netlify.com) and click **Add new site** → **Import an existing project**.
2. Select GitHub and choose your repository.
3. Netlify automatically reads `netlify.toml`:
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `frontend/dist`
4. Under **Site configuration** → **Environment variables**, add:
   - `VITE_API_URL`: Your Render backend URL (e.g., `https://nanba-ai-backend.onrender.com`)
5. Click **Deploy Site**.

### Step 5: Cold Start & 24/7 Uptime Resilience
- **Render Free Tier Sleep Handling:** Render spins down free web services after 15 minutes of inactivity.
- Nanba AI is optimized for fast cold starts (< 1.5 seconds) and provides an ultra-lightweight `/health` endpoint that returns immediately without blocking on external network calls.
- **Tip for 24/7 Availability:** Configure a free uptime monitor (such as [UptimeRobot](https://uptimerobot.com) or [Cron-Job.org](https://cron-job.org)) to ping `https://<your-render-url>/health` every 10 minutes to prevent the free instance from sleeping during campus exam hours.

---

## 9. Privacy, Data Retention & Institutional Boundaries

- **No Surveillance:** No camera access, biometric tracking, or emotion recognition.
- **Private Grievances:** Complaints default to confidential and student identities are protected.
- **Masked Numbers:** Phone numbers are masked (e.g. `******3210`) in staff monitoring lists.
- **Automated 90-Day Deletion:** All conversation records expire and are permanently purged after 90 days via MongoDB Atlas TTL indexing.
