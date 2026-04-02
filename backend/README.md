# Talivra Backend — FastAPI Implementation

Production-ready MVP backend for Talivra, the AI-powered job search and application copilot.

## What's Implemented (Phase 1 ✅)

### ✅ Foundation
- **Database Layer**: SQLAlchemy ORM with 14 tables (users, resumes, jobs, matches, applications, etc.)
- **Configuration**: Environment-based settings with `.env` file
- **Authentication**: JWT-based auth with Supabase integration ready
- **Validation**: Pydantic schemas for all requests/responses

### ✅ Auth System
- `POST /api/auth/register` — Register new user
- `POST /api/auth/login` — Login and get JWT token
- `GET /api/auth/me` — Get current user info
- `POST /api/auth/logout` — Logout (client-side token removal)

### ✅ Profile Management
- `GET /api/profile` — Get user profile
- `PUT /api/profile` — Update profile (name, phone, location, timezone)
- `GET /api/profile/preferences` — Get job preferences
- `PUT /api/profile/preferences` — Update preferences (roles, locations, work authorization)

### ✅ Resume Management
- `POST /api/resumes` — Upload and parse CV with AI (Groq)
- `GET /api/resumes` — List all user's resumes
- `GET /api/resumes/{id}` — Get single resume with parsed data
- `PUT /api/resumes/{id}/primary` — Set resume as primary
- `DELETE /api/resumes/{id}` — Delete resume

### ✅ AI Services
- **Resume Parsing**: Extracts name, email, skills, experience, education from CV
- **Resume Tailoring**: Rewrites resume to match job description (with honesty constraints)
- **Cover Letter Generation**: Creates personalized cover letters
- **Honesty Checker**: Detects fabrications and exaggerations in tailored CVs

---

## Quick Start

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Configure Environment

Create `.env` file (or update existing):

```env
DEBUG=True
APP_HOST=0.0.0.0
APP_PORT=8000

# Supabase credentials (get from Supabase dashboard)
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
SUPABASE_SERVICE_KEY=your-service-key
SUPABASE_DB_URL=postgresql://postgres:password@localhost:5432/talivra

# Groq API key (get from groq.com)
GROQ_API_KEY=your-groq-api-key

# JWT secret (use a strong random key in production)
SECRET_KEY=your-secret-key-change-in-production

# Features
ENABLE_JOB_SCHEDULER=False
JOB_SCAN_INTERVAL_HOURS=3
```

### 3. Run the Server

```bash
# Development mode with auto-reload
python main.py

# Or with uvicorn directly
uvicorn main:app --reload
```

Server will start at `http://localhost:8000`

### 4. View API Docs

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Health Check**: http://localhost:8000/api/health

---

## API Endpoints Reference

### Authentication
```
POST   /api/auth/register        # Register user
POST   /api/auth/login            # Login and get token
GET    /api/auth/me               # Get current user
POST   /api/auth/logout           # Logout
```

### Profile
```
GET    /api/profile               # Get profile
PUT    /api/profile               # Update profile
GET    /api/profile/preferences   # Get preferences
PUT    /api/profile/preferences   # Update preferences
```

### Resumes
```
POST   /api/resumes               # Upload & parse CV
GET    /api/resumes               # List user's CVs
GET    /api/resumes/{id}          # Get single CV
PUT    /api/resumes/{id}/primary  # Set as primary
DELETE /api/resumes/{id}          # Delete CV
```

### Example Usage

**Register:**
```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePassword123",
    "first_name": "John",
    "last_name": "Doe"
  }'
```

**Upload Resume:**
```bash
curl -X POST http://localhost:8000/api/resumes \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@resume.pdf"
```

---

## Project Structure

```
backend/
├── main.py                 # FastAPI app entry point
├── config.py              # Configuration & settings
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables
├── Dockerfile             # Docker container config
│
├── database/
│   ├── __init__.py        # DB session management
│   └── models.py          # SQLAlchemy ORM models (14 tables)
│
├── api/
│   ├── __init__.py        # Route registration
│   ├── auth_routes.py     # Auth endpoints
│   ├── profile_routes.py  # Profile endpoints
│   ├── resume_routes.py   # Resume endpoints
│   ├── job_routes.py      # [TODO] Job search endpoints
│   ├── match_routes.py    # [TODO] Match/approval endpoints
│   └── app_routes.py      # [TODO] Application tracking endpoints
│
├── services/
│   ├── __init__.py
│   ├── ai_service.py      # AI parsing, tailoring, cover letters
│   ├── honesty_checker.py # Fabrication detection
│   ├── job_scraper.py     # [TODO] Job fetching
│   ├── matching_engine.py # [TODO] Job matching logic
│   └── notifications.py   # [TODO] Notification system
│
├── utils/
│   ├── __init__.py
│   └── auth.py            # JWT token & password utilities
│
└── uploads/               # User uploaded files (CVs)
```

---

## Database Schema

### Core Tables (Implemented)

**users** — User accounts
```sql
id (UUID PK) | email (unique) | created_at | updated_at
```

**user_profiles** — User profile data
```sql
id | user_id (FK) | first_name | last_name | phone | location | timezone
preferred_roles | preferred_locations | work_authorization | resume_updated_at
```

**resumes** — User's CVs
```sql
id | user_id (FK) | filename | file_path | parsed_data (JSON) 
file_hash (unique) | is_primary | created_at
```

**jobs** — Job postings
```sql
id | source_id (FK) | title | company | location | job_type | description | url (unique)
posted_at | first_detected_at | salary_min | salary_max | currency | applicant_count
job_hash (unique dedup) | created_at
```

**matches** — User-Job matches with scoring
```sql
id | user_id (FK) | job_id (FK) | match_score | freshness_score | priority_score
match_reason | freshness_label | early_signal | status | created_at
```

**tailored_resumes** — Audit trail of CV tailoring
```sql
id | match_id (FK) | resume_id (FK) | original_content | tailored_content
diff_json | honesty_check_status | honesty_notes
```

**cover_letters** — Generated cover letters
```sql
id | match_id (FK) | company_name | content | tone | generated_at
```

**applications** — Submitted applications
```sql
id | match_id (FK) | user_id (FK) | job_id (FK) | tailored_resume_id
cover_letter_id | submission_type | submission_url | email_to | gmail_draft_link
status | status_updated_at | applied_at | responded_at | notes
```

**follow_ups** — Follow-up reminders
```sql
id | application_id (FK) | user_id (FK) | scheduled_for | template_type
draft_email | sent | sent_at
```

**notifications** — User notifications
```sql
id | user_id (FK) | type | title | body | action_url | read | read_at
```

**audit_logs** — Security & honesty audit trail
```sql
id | user_id (FK) | action | resource_type | resource_id | details
```

---

## AI Service

### Resume Parsing
Extracts structured data from CV text:
- Name, email, phone
- Professional summary
- Skills list
- Experience (title, company, duration)
- Education (degree, institution, year)
- Certifications and projects

**LLM**: Groq (llama-3.3-70b-versatile)

### Resume Tailoring
Rewrites resume to match job description with **strict honesty rules**:

✅ **Allowed**:
- Rephrase existing skills in job language
- Reorder experiences by relevance
- Emphasize relevant projects
- Improve clarity and impact

❌ **Forbidden** (flags as violation):
- Invent skills not in original CV
- Invent work experience
- Change job titles dishonestly
- Add fake degrees/certifications
- Inflate achievements/numbers

### Cover Letter Generation
Creates personalized cover letters that:
- Reference specific skills from resume
- Match job description requirements
- Maintain professional tone
- Keep facts truthful (no fabrication)

### Honesty Checker
Detects fabrications by comparing original vs. tailored CV:
- Invented skills check
- Invented experience check
- Title inflation detection
- Education fabrication check
- Generic AI language patterns

---

## Next Steps (To Be Implemented)

### Phase 2: Job Ingestion (Week 2)
- [ ] RemoteOK scraper
- [ ] Hacker News "Who's Hiring" scraper
- [ ] We Work Remotely RSS scraper
- [ ] Job deduplication logic
- [ ] Background scheduler (3-hour cycle)

### Phase 3: Matching Engine (Week 2-3)
- [ ] Match scoring algorithm
- [ ] Freshness scoring
- [ ] Early opportunity detection
- [ ] Match explanation generation

### Phase 4: CV Tailoring Pipeline (Week 3)
- [ ] Resume tailoring endpoint
- [ ] Cover letter generation endpoint
- [ ] Diff generation and display

### Phase 5: Application Tracking (Week 3-4)
- [ ] Approval queue endpoints
- [ ] Application submission logic
- [ ] Gmail draft generation
- [ ] Status tracking

### Phase 6: Notifications (Week 4)
- [ ] Notification system
- [ ] Email/push notifications
- [ ] Follow-up reminders

---

## Configuration & Deployment

### Local Development
```bash
python main.py
```

### Docker
```bash
docker build -t talivra-backend .
docker run -p 8000:8000 --env-file .env talivra-backend
```

### Production Deployment
- Use environment variables (not `.env` file)
- Set `DEBUG=False`
- Use strong `SECRET_KEY`
- Configure Supabase PostgreSQL connection
- Add CORS restrictions
- Enable HTTPS
- Add rate limiting
- Set up monitoring/logging

---

## Troubleshooting

### "ModuleNotFoundError: No module named 'X'"
Install dependencies: `pip install -r requirements.txt`

### "Connection refused" to database
Check `.env` file — `SUPABASE_DB_URL` must be correct. In development, SQLite is used by default.

### Resume parsing returning empty fields
Check if Groq API key is set. Fallback parser uses regex/keywords when API is unavailable.

### Permission denied uploading files
Create `uploads/` directory: `mkdir uploads`

---

## Testing

### Run Tests (TODO)
```bash
pytest
```

### Manual API Testing
Use Postman, Insomnia, or curl:

```bash
# Get health
curl http://localhost:8000/api/health

# Register
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"Test123!","first_name":"John","last_name":"Doe"}'

# Check API docs
open http://localhost:8000/docs
```

---

## Contributing

This is an MVP. See `TECHNICAL_SPEC.md` for the full architecture and design decisions.

For questions or issues, check the GitHub issues or reach out to the team.

---

## License

Proprietary — Talivra Inc.
