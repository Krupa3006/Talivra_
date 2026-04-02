"""
Pydantic schemas for request/response validation.
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


# ──────────────────────────────────────────────────────────────
# AUTH SCHEMAS
# ──────────────────────────────────────────────────────────────

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    first_name: str
    last_name: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ──────────────────────────────────────────────────────────────
# PROFILE SCHEMAS
# ──────────────────────────────────────────────────────────────

class UserProfileUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    timezone: Optional[str] = None


class UserPreferencesUpdate(BaseModel):
    preferred_roles: List[str] = []
    preferred_locations: List[str] = []
    work_authorization: str = "ANY"


class UserProfileResponse(BaseModel):
    id: str
    user_id: str
    first_name: Optional[str]
    last_name: Optional[str]
    phone: Optional[str]
    location: Optional[str]
    timezone: Optional[str]
    preferred_roles: List[str]
    preferred_locations: List[str]
    work_authorization: str
    resume_updated_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────────────────────
# RESUME SCHEMAS
# ──────────────────────────────────────────────────────────────

class ExperienceItem(BaseModel):
    title: str
    company: str
    duration: str
    description: Optional[str] = None


class EducationItem(BaseModel):
    degree: str
    institution: str
    year: Optional[str] = None


class ProjectItem(BaseModel):
    name: str
    description: Optional[str] = None
    link: Optional[str] = None


class CertificationItem(BaseModel):
    name: str
    issuer: Optional[str] = None
    date: Optional[str] = None


class ParsedResumeData(BaseModel):
    name: str
    email: str
    phone: Optional[str] = None
    summary: Optional[str] = None
    skills: List[str] = []
    experience: List[ExperienceItem] = []
    education: List[EducationItem] = []
    projects: List[ProjectItem] = []
    certifications: List[CertificationItem] = []


class ResumeCreate(BaseModel):
    filename: str
    file_hash: str
    parsed_data: ParsedResumeData
    is_primary: bool = False


class ResumeResponse(BaseModel):
    id: str
    user_id: str
    filename: str
    parsed_data: ParsedResumeData
    is_primary: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ResumeListResponse(BaseModel):
    id: str
    filename: str
    is_primary: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────────────────────
# JOB SCHEMAS
# ──────────────────────────────────────────────────────────────

class JobResponse(BaseModel):
    id: str
    title: str
    company: str
    location: Optional[str]
    job_type: Optional[str]
    description: Optional[str]
    url: str
    posted_at: Optional[datetime]
    first_detected_at: datetime
    salary_min: Optional[float]
    salary_max: Optional[float]
    currency: str
    applicant_count: Optional[int]

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────────────────────
# MATCH SCHEMAS
# ──────────────────────────────────────────────────────────────

class MatchResponse(BaseModel):
    id: str
    user_id: str
    job: JobResponse
    match_score: float
    match_reason: Optional[str]
    freshness_score: float
    freshness_label: Optional[str]
    early_signal: bool
    priority_score: float
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────────────────────
# TAILORED RESUME SCHEMAS
# ──────────────────────────────────────────────────────────────

class DiffSection(BaseModel):
    section: str
    before: str
    after: str


class ResumeDiff(BaseModel):
    sections: List[DiffSection]


class TailoredResumeResponse(BaseModel):
    id: str
    match_id: str
    original_content: str
    tailored_content: str
    diff_json: ResumeDiff
    honesty_check_status: str
    honesty_notes: Optional[str]
    generated_at: datetime

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────────────────────
# COVER LETTER SCHEMAS
# ──────────────────────────────────────────────────────────────

class CoverLetterResponse(BaseModel):
    id: str
    match_id: str
    company_name: Optional[str]
    content: str
    tone: str
    generated_at: datetime

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────────────────────
# APPLICATION SCHEMAS
# ──────────────────────────────────────────────────────────────

class ApplicationCreate(BaseModel):
    match_id: str
    submission_type: str  # "direct_url", "email", "gmail_draft"
    submission_url: Optional[str] = None
    email_to: Optional[str] = None
    gmail_draft_link: Optional[str] = None


class ApplicationUpdateStatus(BaseModel):
    status: str
    responded_at: Optional[datetime] = None
    notes: Optional[str] = None


class ApplicationResponse(BaseModel):
    id: str
    user_id: str
    job: Optional[JobResponse]
    match_id: str
    submission_type: str
    status: str
    applied_at: datetime
    responded_at: Optional[datetime]
    notes: Optional[str]

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────────────────────
# NOTIFICATION SCHEMAS
# ──────────────────────────────────────────────────────────────

class NotificationResponse(BaseModel):
    id: str
    type: str
    title: Optional[str]
    body: Optional[str]
    action_url: Optional[str]
    read: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ──────────────────────────────────────────────────────────────
# DASHBOARD SCHEMAS
# ──────────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_cvs: int
    total_jobs_tracked: int
    total_applied: int
    total_interviewing: int
    total_offered: int
    pending_matches: int
    recent_matches: List[MatchResponse]


class ApprovalQueueResponse(BaseModel):
    match: MatchResponse
    tailored_resume: Optional[TailoredResumeResponse]
    cover_letter: Optional[CoverLetterResponse]
