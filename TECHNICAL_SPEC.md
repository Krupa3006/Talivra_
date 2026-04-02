# Talivra MVP — Complete Technical Specification

## Executive Summary

**Talivra** is an AI-powered job search and application copilot. The MVP focuses on the core workflow: upload CV → AI finds relevant jobs every 3 hours → tailor resume and cover letter → approval queue → apply.

**Quality bar:** Production-ready foundation, honest AI (no fabrication), approval-first workflow, extensible architecture.

---

## 1. PRODUCT CRITIQUE

### ✅ What's Right
- **Clear value prop**: "Spend 10 minutes approving. Let Talivra do the rest."
- **Honest AI guardrails**: Non-negotiable. Builds user trust.
- **Approval workflow**: Not a black-box auto-apply tool. User stays in control.
- **Early job detection**: Timing advantage = strong differentiator.
- **3-hour scan cycle**: Realistic for MVP, scales easily.

### ⚠️ What Needs Attention
- **Database schema**: Must support job deduplication, user profiles, multiple CVs, application history, honesty audits.
- **Job matching logic**: Currently missing freshness scoring and early detection signals.
- **CV tailoring safety**: Need to detect when fabrication might happen and flag it.
- **Notification system**: Essential for the 3-hour scan to add value.
- **Application history**: Must track what was applied, when, diff of CV used, to enable follow-ups.
- **Cover letter templating**: Generic cover letters hurt conversion. Need smart personalization with honesty checks.

### 🚀 Strategic Improvements for MVP
1. **Add freshness scoring** to job matches (time since posting, low applicant count signal).
2. **Implement diff view** showing exactly what changed in the CV.
3. **Build notification pipeline** to alert users of new high-match jobs.
4. **Add match explanation** ("Why this job matched you") for transparency.
5. **Support multiple CVs** so users can maintain different versions.
6. **Track applications** with timestamps, diff used, and status updates.

---

## 2. ARCHITECTURE OVERVIEW

```
┌─────────────────────────────────────────────────────────────────┐
│                         TALIVRA MVP                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────────┐  ┌──────────────────────────────────────┐  │
│  │   FRONTEND       │  │      BACKEND (FastAPI)               │  │
│  │ (Next.js/React)  │  │                                      │  │
│  │                  │  │ ┌────────────────────────────────┐   │  │
│  │ • Landing        │◄─►│  Auth / User Management        │   │  │
│  │ • Onboarding     │  │ ┌────────────────────────────────┐   │  │
│  │ • Dashboard      │◄─►│  CV Upload & Parsing (AI)      │   │  │
│  │ • Job Feed       │  │ ┌────────────────────────────────┐   │  │
│  │ • Approval Queue │◄─►│  Job Ingestion (Scrapers)      │   │  │
│  │ • Tracker        │  │ ┌────────────────────────────────┐   │  │
│  │ • Settings       │◄─►│  Matching Engine               │   │  │
│  │                  │  │ ┌────────────────────────────────┐   │  │
│  │                  │  │  CV Tailoring (Honesty Guard)  │   │  │
│  │                  │  │ ┌────────────────────────────────┐   │  │
│  │                  │  │  Cover Letter Generation       │   │  │
│  │                  │  │ ┌────────────────────────────────┐   │  │
│  │                  │  │  Application Submission        │   │  │
│  │                  │  │ ┌────────────────────────────────┐   │  │
│  │                  │  │  Notification Service          │   │  │
│  │                  │  │ ┌────────────────────────────────┐   │  │
│  │                  │  │  Background Jobs (3-hr scan)   │   │  │
│  │                  │  │                                      │  │
│  └──────────────────┘  └──────────────────────────────────────┘  │
│         │                            │                           │
│         └────────────────┬───────────┘                           │
│                          │                                       │
│          ┌───────────────┴────────────────┐                      │
│          │                                │                      │
│    ┌─────▼──────┐              ┌──────────▼────┐                │
│    │  Supabase  │              │   Job Sources │                │
│    │            │              │                │                │
│    │ • Auth     │              │ • RemoteOK    │                │
│    │ • Postgres │              │ • HN "Hiring" │                │
│    │ • Storage  │              │ • We Work     │                │
│    │ • Realtime │              │ • LinkedIn    │                │
│    └────────────┘              │ • (Extensible)│                │
│                                └────────────────┘                │
│                                                                   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. CORE PIPELINES

### A. Job Ingestion Pipeline (Every 3 hours)

```
┌─────────────────────────────────────────────────────────────┐
│ 1. JOB FETCHING (every 3 hours)                             │
│    - RemoteOK API                                            │
│    - HN "Who is Hiring" feed                                │
│    - We Work Remotely RSS                                   │
│    └─> List of raw job objects                             │
├─────────────────────────────────────────────────────────────┤
│ 2. NORMALIZATION & DEDUPLICATION                            │
│    - Normalize to standard schema                           │
│    - Check for duplicates (title + company + location)     │
│    - Store in jobs table with metadata                     │
│    └─> Deduplicated job list                              │
├─────────────────────────────────────────────────────────────┤
│ 3. FOR EACH USER PROFILE                                    │
│    - Calculate match_score against job                      │
│    - Calculate freshness_score                              │
│    - Detect early opportunity signals                       │
│    - If score >= threshold: create pending match           │
│    └─> Pending matches stored                             │
├─────────────────────────────────────────────────────────────┤
│ 4. AI PROCESSING (for pending matches)                      │
│    - Tailor CV (honesty check)                             │
│    - Generate cover letter                                  │
│    - Generate CV diff                                       │
│    - Store in tailored_resumes table                       │
│    └─> Ready for approval                                 │
├─────────────────────────────────────────────────────────────┤
│ 5. NOTIFICATIONS                                            │
│    - Group by user                                          │
│    - Send "3 new high-match jobs" alert                    │
│    └─> User inbox updated                                 │
└─────────────────────────────────────────────────────────────┘
```

### B. User Approval Workflow

```
Dashboard → Approval Queue
    │
    ├─ Show Job Card (title, company, score, why matched)
    │
    ├─ Show Original CV (read-only)
    │
    ├─ Show Tailored CV with Diff
    │    └─ Highlights: what changed, why (honesty check)
    │
    ├─ Show AI-Generated Cover Letter
    │    └─ Can edit before submitting
    │
    └─ Action Buttons:
         ├─ [Skip] → Move to next
         ├─ [Edit] → Modify CV/letter
         └─ [Approve & Submit] → Apply
```

### C. Honesty Verification Pipeline

```
CV Tailoring → AI Honesty Check

ALLOWED:
 ✓ Rephrase existing skills in job language
 ✓ Reorder bullet points by relevance
 ✓ Emphasize existing projects/achievements
 ✓ Improve clarity of experience
 ✓ Surface real GitHub/project data

FORBIDDEN (FLAG IF DETECTED):
 ✗ Invent skills not in original CV
 ✗ Invent job titles or companies
 ✗ Add fake certifications
 ✗ Inflate numbers/achievements
 ✗ Hide gaps dishonestly

AUDIT LOG:
 → Store all tailored CVs + orig CV + diff
 → Track which user approved what
 → Flag matches where honesty check failed
```

---

## 4. DATABASE SCHEMA (Supabase/PostgreSQL)

### Core Tables

```sql
-- Users
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email TEXT UNIQUE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    -- Auth handled by Supabase
);

-- User Profiles
CREATE TABLE user_profiles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    first_name TEXT,
    last_name TEXT,
    phone TEXT,
    location TEXT,
    timezone TEXT,
    preferred_roles TEXT[],
    preferred_locations TEXT[],
    work_authorization TEXT, -- "EU", "USA", "ANY"
    resume_updated_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Resumes/CVs
CREATE TABLE resumes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    file_path TEXT, -- Path in Supabase Storage
    parsed_data JSONB NOT NULL DEFAULT '{}',
    -- Parsed fields:
    -- {
    --   name: string,
    --   email: string,
    --   phone: string,
    --   summary: string,
    --   skills: [string],
    --   experience: [{title, company, duration, description}],
    --   education: [{degree, institution, year}],
    --   certifications: [{name, issuer, date}],
    --   projects: [{name, description, link}]
    -- }
    hash TEXT, -- SHA256 of raw file, for dedup
    is_primary BOOLEAN DEFAULT false,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(user_id, hash)
);

-- Job Sources Configuration
CREATE TABLE job_sources (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT UNIQUE NOT NULL, -- "remoteok", "hackernews", "weworkremotely", etc
    url TEXT,
    enabled BOOLEAN DEFAULT true,
    scraper_config JSONB DEFAULT '{}', -- Source-specific config
    last_scanned_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Jobs
CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_id UUID REFERENCES job_sources(id),
    external_id TEXT, -- Source's unique ID
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT,
    job_type TEXT, -- "full-time", "contract", "part-time"
    description TEXT,
    url TEXT UNIQUE NOT NULL,
    posted_at TIMESTAMPTZ,
    first_detected_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ,
    
    -- Metadata
    salary_min DECIMAL,
    salary_max DECIMAL,
    currency TEXT DEFAULT 'USD',
    applicant_count INT,
    
    -- Indexing for dedup
    hash TEXT UNIQUE, -- Hash of title + company + location for dedup
    
    created_at TIMESTAMPTZ DEFAULT now(),
    INDEX ON source_id,
    INDEX ON posted_at,
    INDEX ON company
);

-- Matches (per user per job)
CREATE TABLE matches (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID REFERENCES jobs(id) ON DELETE CASCADE,
    
    -- Scoring
    match_score DECIMAL DEFAULT 0, -- 0-10 scale
    match_reason TEXT, -- "Strong skills match", "Location preferred"
    freshness_score DECIMAL DEFAULT 0, -- 0-1 scale
    freshness_label TEXT, -- "Very Fresh", "Fresh", "Recent", "Standard"
    early_signal BOOLEAN DEFAULT false,
    priority_score DECIMAL, -- final_priority = match * 0.7 + freshness * 0.3
    
    -- Status
    status TEXT DEFAULT 'pending', -- "pending", "approved", "applied", "skipped", "rejected"
    
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(user_id, job_id),
    INDEX ON user_id,
    INDEX ON status,
    INDEX ON priority_score DESC
);

-- Tailored Resumes (audit trail)
CREATE TABLE tailored_resumes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    match_id UUID REFERENCES matches(id) ON DELETE CASCADE,
    resume_id UUID REFERENCES resumes(id) ON DELETE SET NULL,
    
    original_content TEXT, -- Original resume text
    tailored_content TEXT, -- Tailored version
    diff_json JSONB, -- {sections: [{section, before, after}]}
    
    honesty_check_status TEXT DEFAULT 'pending', -- "passed", "failed", "warning"
    honesty_notes TEXT, -- Flagged issues if any
    
    generated_at TIMESTAMPTZ DEFAULT now()
);

-- Cover Letters
CREATE TABLE cover_letters (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    match_id UUID REFERENCES matches(id) ON DELETE CASCADE,
    
    company_name TEXT,
    content TEXT,
    tone TEXT, -- "professional", "friendly", "enthusiastic"
    
    generated_at TIMESTAMPTZ DEFAULT now()
);

-- Applications (submitted)
CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    match_id UUID REFERENCES matches(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID REFERENCES jobs(id) ON DELETE SET NULL,
    
    tailored_resume_id UUID REFERENCES tailored_resumes(id),
    cover_letter_id UUID REFERENCES cover_letters(id),
    
    -- Submission method
    submission_type TEXT NOT NULL, -- "direct_url", "email", "gmail_draft"
    submission_url TEXT, -- For direct URL applications
    email_to TEXT, -- For email applications
    gmail_draft_link TEXT, -- For Gmail draft
    
    -- Tracking
    status TEXT DEFAULT 'applied', -- "applied", "reviewing", "interviewed", "offered", "rejected", "withdrawn"
    status_updated_at TIMESTAMPTZ,
    
    applied_at TIMESTAMPTZ DEFAULT now(),
    responded_at TIMESTAMPTZ,
    
    notes TEXT, -- User notes on the application
    
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    INDEX ON user_id,
    INDEX ON status,
    INDEX ON applied_at
);

-- Follow-ups
CREATE TABLE follow_ups (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    application_id UUID REFERENCES applications(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    
    scheduled_for TIMESTAMPTZ,
    template_type TEXT, -- "7_day_followup", "custom"
    draft_email TEXT,
    sent BOOLEAN DEFAULT false,
    sent_at TIMESTAMPTZ,
    
    created_at TIMESTAMPTZ DEFAULT now(),
    INDEX ON user_id,
    INDEX ON scheduled_for
);

-- Notifications
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    
    type TEXT NOT NULL, -- "new_matches", "application_status", "followup_reminder"
    title TEXT,
    body TEXT,
    action_url TEXT,
    
    read BOOLEAN DEFAULT false,
    read_at TIMESTAMPTZ,
    
    created_at TIMESTAMPTZ DEFAULT now(),
    INDEX ON user_id,
    INDEX ON read,
    INDEX ON created_at DESC
);

-- Audit Log (for honesty + security)
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action TEXT, -- "cv_upload", "resume_tailored", "application_submitted", "match_approved"
    resource_type TEXT, -- "resume", "match", "application"
    resource_id UUID,
    details JSONB,
    created_at TIMESTAMPTZ DEFAULT now(),
    INDEX ON user_id,
    INDEX ON created_at
);
```

---

## 5. KEY ALGORITHMS

### Matching Score
```python
def calculate_match(user_profile, job):
    """
    Score 0-10: How well does job match user?
    """
    score = 0
    
    # Skills match (40%)
    user_skills = set(s.lower() for s in user_profile.skills)
    job_keywords = extract_keywords(job.description)
    skill_overlap = len(user_skills & job_keywords) / len(job_keywords)
    score += skill_overlap * 4
    
    # Location match (20%)
    if job.location in user_profile.preferred_locations:
        score += 2
    
    # Role title match (20%)
    if similar(job.title, user_profile.preferred_roles):
        score += 2
    
    # Seniority match (20%)
    score += seniority_match(user_profile.experience_level, job)
    
    return min(score, 10)

def calculate_freshness(job_posted_at, job_first_detected_at):
    """
    Score 0-1: How fresh is this opportunity?
    """
    hours_since_posting = (now() - job_posted_at).hours
    
    if hours_since_posting <= 3:
        return 0.9  # "Very Fresh"
    elif hours_since_posting <= 24:
        return 0.7  # "Fresh"
    elif hours_since_posting <= 72:
        return 0.4  # "Recent"
    else:
        return 0.1  # "Standard"

def calculate_priority(match_score, freshness_score):
    """
    Final priority = weighted combination
    """
    return match_score * 0.7 + freshness_score * 0.3
```

### Honesty Verification
```python
def check_honesty(original_cv, tailored_cv, job_description):
    """
    Flag if tailored CV appears to fabricate or exaggerate.
    """
    violations = []
    
    # Check 1: No invented skills
    orig_skills = set(original_cv.skills)
    new_skills = set(tailored_cv.skills)
    invented = new_skills - orig_skills
    if invented:
        violations.append(f"New skills not in original CV: {invented}")
    
    # Check 2: No invented experience
    orig_companies = set(e.company for e in original_cv.experience)
    new_companies = set(e.company for e in tailored_cv.experience)
    if not new_companies <= orig_companies:
        violations.append("New work experience detected")
    
    # Check 3: No inflated titles (same role, same company)
    for new_exp in tailored_cv.experience:
        orig_exp = find_matching_experience(original_cv, new_exp.company, new_exp.year)
        if orig_exp and new_exp.title != orig_exp.title:
            violations.append(f"Changed title at {new_exp.company}")
    
    # Check 4: Detect suspiciously generic language (likely AI-generated)
    if is_generic(tailored_cv.summary):
        violations.append("Summary appears overly generic or AI-generated")
    
    if violations:
        return {"status": "warning", "issues": violations}
    return {"status": "passed"}
```

---

## 6. API ENDPOINTS

### Authentication
```
POST   /api/auth/register
POST   /api/auth/login
POST   /api/auth/logout
GET    /api/auth/me
```

### Profile Management
```
GET    /api/profile
PUT    /api/profile
GET    /api/profile/preferences
PUT    /api/profile/preferences
```

### Resume Management
```
POST   /api/resumes              # Upload + parse CV
GET    /api/resumes              # List user's CVs
GET    /api/resumes/{id}         # Get single CV
PUT    /api/resumes/{id}         # Update/edit parsed data
DELETE /api/resumes/{id}         # Delete CV
PUT    /api/resumes/{id}/primary # Set as primary
```

### Job Search & Browsing
```
GET    /api/jobs/search?q=...&source=...  # Search across sources
GET    /api/jobs/trending                  # Trending jobs
GET    /api/jobs/{id}                      # Get single job
```

### Matches & Approval Queue
```
GET    /api/matches?status=pending         # Approval queue
GET    /api/matches/{id}                   # Match detail + diff
POST   /api/matches/{id}/approve           # Approve + submit
POST   /api/matches/{id}/skip              # Skip match
PUT    /api/matches/{id}/edit              # Edit before approval
```

### Application Tracking
```
GET    /api/applications                   # All applications (tracker)
GET    /api/applications/{id}              # Single application detail
PUT    /api/applications/{id}/status       # Update status (interviewed, etc)
POST   /api/applications/{id}/notes        # Add notes
GET    /api/applications/{id}/history      # Email/SMS conversation history (future)
```

### Notifications
```
GET    /api/notifications                  # Get user's notifications
PUT    /api/notifications/{id}/read        # Mark as read
DELETE /api/notifications/{id}             # Dismiss
```

### Dashboard & Stats
```
GET    /api/dashboard                      # Overview stats
GET    /api/stats/applications-by-status   # Pie chart data
GET    /api/stats/response-rate            # Analytics
```

---

## 7. IMPLEMENTATION PHASES

### Phase 1: Foundation (Week 1)
**Goal:** User auth + CV upload + basic parsing

- [ ] Supabase setup (auth, database, storage)
- [ ] User registration & login
- [ ] Profile creation (name, location, preferences)
- [ ] CV upload to Supabase Storage
- [ ] Resume parsing with Groq (structured JSON)
- [ ] Parsed data preview in dashboard
- [ ] Test auth + upload flow end-to-end

**Output:** User can sign up, upload CV, see parsed data.

---

### Phase 2: Job Ingestion (Week 1-2)
**Goal:** Scrape + deduplicate jobs + store

- [ ] Job source integrations (RemoteOK, HN, We Work Remotely)
- [ ] Normalize job data to standard schema
- [ ] Deduplication logic (hash on title + company + location)
- [ ] Store in jobs table
- [ ] Background job runner (Celery or APScheduler for 3-hour cycle)
- [ ] Basic job listing UI

**Output:** Jobs are fetched every 3 hours, stored, searchable.

---

### Phase 3: Matching Engine (Week 2)
**Goal:** Score jobs against user profile

- [ ] Implement match_score algorithm (skills, location, seniority)
- [ ] Implement freshness_score algorithm
- [ ] Implement early opportunity detection
- [ ] Calculate priority_score (0.7 * match + 0.3 * freshness)
- [ ] Create matches in DB when score >= threshold
- [ ] UI: Display matches with score + reason

**Output:** Jobs are matched to user, shown in dashboard with explanations.

---

### Phase 4: CV Tailoring (Week 2-3)
**Goal:** Tailor CV + generate diff + honesty check

- [ ] CV tailoring prompt (Groq, with honesty constraints)
- [ ] Diff algorithm (show what changed)
- [ ] Store tailored_resumes with original + diff
- [ ] Honesty verification (flag fabrications)
- [ ] UI: Show side-by-side original vs tailored with highlights

**Output:** For each match, generate tailored CV with diff. Flag if honesty issues.

---

### Phase 5: Cover Letter Generation (Week 3)
**Goal:** AI-generated, personalized cover letters

- [ ] Cover letter prompt (company-aware, skill-focused)
- [ ] Store in cover_letters table
- [ ] Allow user edits before approval
- [ ] Tone selection (professional, friendly, etc)

**Output:** Cover letters generated for each job, editable.

---

### Phase 6: Approval Queue (Week 3)
**Goal:** User reviews and approves matches before apply

- [ ] Approval queue UI (card-based flow)
- [ ] Show job → original CV → tailored CV diff → cover letter
- [ ] Skip / Edit / Approve buttons
- [ ] Mark as approved in matches table

**Output:** User can review and approve/skip matches.

---

### Phase 7: Application Submission (Week 4)
**Goal:** Apply to jobs (with different methods)

- [ ] For external job boards: prepare package, link to apply
- [ ] For email applications: generate Gmail draft (not auto-send)
- [ ] Track submission in applications table
- [ ] Update match status to "applied"

**Output:** User can apply to jobs via approval queue.

---

### Phase 8: Application Tracking (Week 4)
**Goal:** Kanban/list view of all applications

- [ ] Dashboard: Kanban board (Applied → Interviewing → Offered → Rejected)
- [ ] Status updates (user can change status)
- [ ] Notes field for each application
- [ ] Stats: total applied, response rate, etc

**Output:** User can track all applications in one place.

---

### Phase 9: Notifications & Reminders (Week 4)
**Goal:** Alert user to new matches and follow-ups

- [ ] 3-hour scan → generate notifications for new high-match jobs
- [ ] Push/email notifications (start with in-app)
- [ ] 7-day follow-up suggestions
- [ ] Notification settings (notification preferences)

**Output:** Users get alerted when new matches are ready. Reminders for follow-ups.

---

### Phase 10: Polish & Launch (Week 5)
**Goal:** QA, security, performance, mobile responsiveness

- [ ] End-to-end testing (auth → upload → match → apply → track)
- [ ] Security audit (auth, file uploads, API endpoints)
- [ ] Mobile responsiveness
- [ ] Error handling & user feedback
- [ ] Monitoring & logging setup
- [ ] Documentation for deployment

**Output:** Production-ready MVP ready to launch.

---

## 8. TECH STACK (FINAL)

### Frontend
- **Next.js** (App Router)
- **TypeScript**
- **Tailwind CSS**
- **shadcn/ui** (component library)
- **React Query** (data fetching)
- **Zustand** (state management, if needed)

### Backend
- **FastAPI** (main API)
- **Python 3.11+**
- **SQLAlchemy** (ORM, optional but recommended)
- **Pydantic** (validation)

### Database & Auth
- **Supabase** (PostgreSQL + Auth + Storage + Realtime)

### AI
- **Groq** (fast LLM for tailoring, cover letters)
- **Bytez** or **Groq** for resume parsing

### Background Jobs
- **APScheduler** (simpler, no external dependencies)
- OR **Celery + Redis** (if you add queuing later)

### Infrastructure
- **Docker** (containerization)
- **Vercel** (frontend deployment)
- **Railway/Fly.io** (backend deployment)

---

## 9. FOLDER STRUCTURE

```
talivra/
├── frontend/                  # Next.js app
│   ├── app/
│   │   ├── (auth)/
│   │   │   ├── login/
│   │   │   ├── register/
│   │   │   └── onboarding/
│   │   ├── (dashboard)/
│   │   │   ├── dashboard/
│   │   │   ├── profile/
│   │   │   ├── matches/        # Approval queue
│   │   │   ├── applications/   # Tracker
│   │   │   └── settings/
│   │   └── page.tsx            # Landing page
│   ├── components/
│   │   ├── auth/
│   │   ├── dashboard/
│   │   ├── jobs/
│   │   ├── matches/
│   │   ├── tracker/
│   │   └── common/
│   ├── hooks/
│   ├── lib/
│   │   ├── api.ts              # API client
│   │   ├── auth.ts
│   │   └── utils.ts
│   ├── styles/
│   ├── .env.local
│   └── package.json
│
├── backend/                    # FastAPI
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py             # FastAPI app
│   │   ├── config.py           # Environment, settings
│   │   ├── api/
│   │   │   ├── auth.py
│   │   │   ├── resumes.py
│   │   │   ├── jobs.py
│   │   │   ├── matches.py
│   │   │   ├── applications.py
│   │   │   └── notifications.py
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── resume.py
│   │   │   ├── job.py
│   │   │   ├── match.py
│   │   │   └── application.py
│   │   ├── services/
│   │   │   ├── ai_service.py   # CV parsing, tailoring, cover letters
│   │   │   ├── matching_service.py
│   │   │   ├── job_service.py
│   │   │   ├── honesty_checker.py
│   │   │   └── notification_service.py
│   │   ├── scrapers/
│   │   │   ├── remoteok.py
│   │   │   ├── hackernews.py
│   │   │   ├── weworkremotely.py
│   │   │   └── base_scraper.py
│   │   ├── background/
│   │   │   ├── scheduler.py    # 3-hour job scan
│   │   │   └── tasks.py        # Background tasks
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   └── models.py       # SQLAlchemy models
│   │   └── utils/
│   │       ├── logging.py
│   │       └── helpers.py
│   ├── .env
│   ├── requirements.txt
│   └── Dockerfile
│
├── docker-compose.yml          # Local dev setup
├── .gitignore
└── README.md
```

---

## 10. CRITICAL IMPLEMENTATION DETAILS

### Honesty Guardrails (MUST IMPLEMENT)

```python
# In ai_service.py
class HonestyChecker:
    FORBIDDEN_PATTERNS = [
        r"(demonstrated|proficient|experienced with) \[SKILL_NOT_IN_CV\]",
        r"Lead(?:ing)? (team|projects) .* \[NOT_IN_EXPERIENCE\]",
        r"(BS|MS|PhD) in .* \[NOT_IN_EDUCATION\]"
    ]
    
    def verify_tailored_cv(self, original, tailored):
        """
        Compare original and tailored CV.
        Return: {status: "passed"|"warning"|"failed", issues: []}
        """
        # Implementation in Phase 4
```

### Resume Diffing (MUST IMPLEMENT)

```python
def generate_diff(original_text, tailored_text):
    """
    Show user exactly what changed.
    Return: [
        {section: "Summary", before: "...", after: "..."},
        {section: "Experience", before: "...", after: "..."},
    ]
    """
    # Use difflib or similar
    # Highlight additions/removals
```

### Job Deduplication (IMPORTANT)

```python
def deduplicate_jobs(jobs: list[dict]) -> list[dict]:
    """
    Hash on: title + company + location
    Prevent duplicates across sources
    """
    seen = {}
    unique = []
    for job in jobs:
        hash_key = hash_job(job)
        if hash_key not in seen:
            seen[hash_key] = True
            unique.append(job)
    return unique
```

### 3-Hour Scheduled Job (CRITICAL)

```python
# In background/scheduler.py
from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()

@scheduler.scheduled_job('interval', hours=3)
async def scan_and_match_jobs():
    """
    Every 3 hours:
    1. Fetch jobs from all sources
    2. Deduplicate
    3. For each user, calculate matches
    4. Tailor CVs for high-match jobs
    5. Send notifications
    """
    # Implementation in Phase 2-3
```

---

## 11. IMMEDIATE NEXT STEPS (BEFORE CODING)

1. **Supabase Setup**
   - Create Supabase project
   - Set up PostgreSQL database
   - Configure Auth (Supabase Auth)
   - Create Storage bucket for CVs
   - Run migration scripts to create tables

2. **API Keys**
   - Groq API key for LLM (tailoring, cover letters, parsing)
   - Bytez or another LLM for fallback
   - Optional: Google OAuth for Gmail integration

3. **Frontend Framework**
   - Initialize Next.js project with TypeScript
   - Install Tailwind + shadcn/ui
   - Set up authentication flow with Supabase

4. **Backend Setup**
   - FastAPI project structure
   - Supabase client integration
   - Environment configuration

---

## 12. SUCCESS METRICS FOR MVP LAUNCH

- ✅ User can register and log in
- ✅ User can upload CV and see parsed data
- ✅ Jobs are fetched every 3 hours
- ✅ User receives 3+ personalized matches in first 24 hours
- ✅ Tailored CVs show clear diffs
- ✅ User can approve and apply to jobs
- ✅ Application tracker shows all submissions
- ✅ Honesty checks flag any issues
- ✅ Mobile-responsive UI
- ✅ No performance issues (sub-2s API responses)
- ✅ Notification system working

---

## READY TO BUILD?

Once you confirm this spec is solid and answer any clarifying questions, we'll move to **Phase-by-phase code generation**.

Each phase will have:
- Frontend components
- Backend API routes
- Database migrations
- Tests

Let's build this! 🚀
