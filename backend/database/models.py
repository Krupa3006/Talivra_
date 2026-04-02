"""
SQLAlchemy models for Talivra database schema.
"""
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, Text, DateTime, JSON,
    ForeignKey, UniqueConstraint, Index, ARRAY, DECIMAL, Enum
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
import uuid

Base = declarative_base()


def generate_uuid():
    return str(uuid.uuid4())


# ──────────────────────────────────────────────────────────────
# USERS & PROFILES
# ──────────────────────────────────────────────────────────────

class User(Base):
    """User account (auth handled by Supabase)"""
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    profile = relationship("UserProfile", uselist=False, back_populates="user", cascade="all, delete-orphan")
    resumes = relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    matches = relationship("Match", back_populates="user", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="user", cascade="all, delete-orphan")


class UserProfile(Base):
    """User profile and preferences"""
    __tablename__ = "user_profiles"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    
    first_name = Column(String(255))
    last_name = Column(String(255))
    phone = Column(String(20))
    location = Column(String(255))
    timezone = Column(String(50))
    
    # Career preferences
    preferred_roles = Column(ARRAY(String), default=[])  # ["Data Scientist", "ML Engineer"]
    preferred_locations = Column(ARRAY(String), default=[])  # ["Remote", "Europe"]
    work_authorization = Column(String(50), default="ANY")  # "EU", "USA", "ANY"
    
    # Profile state
    resume_updated_at = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="profile")


# ──────────────────────────────────────────────────────────────
# RESUMES / CVs
# ──────────────────────────────────────────────────────────────

class Resume(Base):
    """User's CV/Resume"""
    __tablename__ = "resumes"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500))  # Path in Supabase Storage
    
    # Parsed resume data
    parsed_data = Column(JSON, default={})
    # {
    #   "name": "John Doe",
    #   "email": "john@example.com",
    #   "phone": "+1234567890",
    #   "summary": "...",
    #   "skills": ["Python", "SQL", "ML"],
    #   "experience": [{"title": "...", "company": "...", "duration": "...", "description": "..."}],
    #   "education": [{"degree": "BS", "institution": "MIT", "year": "2020"}],
    #   "certifications": [],
    #   "projects": []
    # }
    
    file_hash = Column(String(64), unique=True, nullable=False)  # SHA256 hash for dedup
    is_primary = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="resumes")
    tailored_resumes = relationship("TailoredResume", back_populates="resume", cascade="all, delete-orphan")


# ──────────────────────────────────────────────────────────────
# JOBS
# ──────────────────────────────────────────────────────────────

class JobSource(Base):
    """Job board/source configuration"""
    __tablename__ = "job_sources"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(100), unique=True, nullable=False)  # "remoteok", "hackernews", etc
    url = Column(String(500))
    enabled = Column(Boolean, default=True)
    scraper_config = Column(JSON, default={})  # Source-specific config
    last_scanned_at = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    jobs = relationship("Job", back_populates="source")


class Job(Base):
    """Job posting"""
    __tablename__ = "jobs"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    source_id = Column(String(36), ForeignKey("job_sources.id", ondelete="SET NULL"), index=True)
    
    external_id = Column(String(255))  # Job ID from source
    
    title = Column(String(255), nullable=False)
    company = Column(String(255), nullable=False)
    location = Column(String(255))
    job_type = Column(String(50))  # "full-time", "contract", "part-time"
    description = Column(Text)
    url = Column(String(500), unique=True, nullable=False, index=True)
    
    posted_at = Column(DateTime)  # When job was posted
    first_detected_at = Column(DateTime, default=datetime.utcnow)  # When we first scraped it
    updated_at = Column(DateTime, onupdate=datetime.utcnow)
    
    # Metadata
    salary_min = Column(DECIMAL(10, 2))
    salary_max = Column(DECIMAL(10, 2))
    currency = Column(String(3), default="USD")
    applicant_count = Column(Integer)
    
    # Deduplication
    job_hash = Column(String(64), unique=True)  # Hash of title + company + location
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Indexes
    __table_args__ = (
        Index('idx_job_posted_at', 'posted_at'),
        Index('idx_job_company', 'company'),
        Index('idx_job_first_detected_at', 'first_detected_at'),
    )
    
    # Relationships
    source = relationship("JobSource", back_populates="jobs")
    matches = relationship("Match", back_populates="job", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="job")


# ──────────────────────────────────────────────────────────────
# MATCHING & TAILORING
# ──────────────────────────────────────────────────────────────

class MatchStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    APPLIED = "applied"
    SKIPPED = "skipped"
    REJECTED = "rejected"


class Match(Base):
    """User-Job match with scoring"""
    __tablename__ = "matches"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Scoring
    match_score = Column(DECIMAL(4, 2), default=0)  # 0-10 scale
    match_reason = Column(String(500))  # Why it matched
    
    freshness_score = Column(DECIMAL(4, 2), default=0)  # 0-1 scale
    freshness_label = Column(String(50))  # "Very Fresh", "Fresh", "Recent", "Standard"
    
    early_signal = Column(Boolean, default=False)  # Early opportunity?
    priority_score = Column(DECIMAL(4, 2))  # Final priority = 0.7 * match + 0.3 * freshness
    
    # Status
    status = Column(String(50), default=MatchStatus.PENDING.value, index=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Unique constraint
    __table_args__ = (
        UniqueConstraint('user_id', 'job_id', name='uq_user_job_match'),
        Index('idx_match_priority', 'priority_score'),
    )
    
    # Relationships
    user = relationship("User", back_populates="matches")
    job = relationship("Job", back_populates="matches")
    tailored_resume = relationship("TailoredResume", uselist=False, back_populates="match", cascade="all, delete-orphan")
    cover_letter = relationship("CoverLetter", uselist=False, back_populates="match", cascade="all, delete-orphan")
    application = relationship("Application", uselist=False, back_populates="match", cascade="all, delete-orphan")


class TailoredResume(Base):
    """Tailored resume for a job match (audit trail)"""
    __tablename__ = "tailored_resumes"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    match_id = Column(String(36), ForeignKey("matches.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    resume_id = Column(String(36), ForeignKey("resumes.id", ondelete="SET NULL"))
    
    original_content = Column(Text)  # Original resume text
    tailored_content = Column(Text)  # Tailored version
    diff_json = Column(JSON, default={})  # {sections: [{section, before, after}]}
    
    # Honesty check
    honesty_check_status = Column(String(50), default="pending")  # "passed", "warning", "failed"
    honesty_notes = Column(Text)  # Issues if any
    
    generated_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    match = relationship("Match", back_populates="tailored_resume")
    resume = relationship("Resume", back_populates="tailored_resumes")


class CoverLetter(Base):
    """AI-generated cover letter"""
    __tablename__ = "cover_letters"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    match_id = Column(String(36), ForeignKey("matches.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    
    company_name = Column(String(255))
    content = Column(Text)
    tone = Column(String(50), default="professional")  # "professional", "friendly", "enthusiastic"
    
    generated_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    match = relationship("Match", back_populates="cover_letter")


# ──────────────────────────────────────────────────────────────
# APPLICATIONS
# ──────────────────────────────────────────────────────────────

class ApplicationStatus(str, enum.Enum):
    APPLIED = "applied"
    REVIEWING = "reviewing"
    INTERVIEWED = "interviewed"
    OFFERED = "offered"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class Application(Base):
    """Submitted application (tracks user actions)"""
    __tablename__ = "applications"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    match_id = Column(String(36), ForeignKey("matches.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("jobs.id", ondelete="SET NULL"))
    
    tailored_resume_id = Column(String(36), ForeignKey("tailored_resumes.id", ondelete="SET NULL"))
    cover_letter_id = Column(String(36), ForeignKey("cover_letters.id", ondelete="SET NULL"))
    
    # Submission method
    submission_type = Column(String(50), nullable=False)  # "direct_url", "email", "gmail_draft"
    submission_url = Column(String(500))  # Link to apply (for direct_url)
    email_to = Column(String(255))  # Email address (for email)
    gmail_draft_link = Column(String(500))  # Gmail draft URL
    
    # Tracking
    status = Column(String(50), default=ApplicationStatus.APPLIED.value, index=True)
    status_updated_at = Column(DateTime)
    
    applied_at = Column(DateTime, default=datetime.utcnow)
    responded_at = Column(DateTime)  # When company responded
    
    notes = Column(Text)  # User notes
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Indexes
    __table_args__ = (
        Index('idx_app_user_status', 'user_id', 'status'),
        Index('idx_app_applied_at', 'applied_at'),
    )
    
    # Relationships
    match = relationship("Match", back_populates="application")
    user = relationship("User", back_populates="applications")
    job = relationship("Job", back_populates="applications")
    follow_ups = relationship("FollowUp", back_populates="application", cascade="all, delete-orphan")


class FollowUp(Base):
    """Follow-up email reminder"""
    __tablename__ = "follow_ups"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    application_id = Column(String(36), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    scheduled_for = Column(DateTime, nullable=False)
    template_type = Column(String(50), default="7_day_followup")
    draft_email = Column(Text)
    sent = Column(Boolean, default=False)
    sent_at = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_followup_scheduled', 'scheduled_for'),
    )
    
    # Relationships
    application = relationship("Application", back_populates="follow_ups")


# ──────────────────────────────────────────────────────────────
# NOTIFICATIONS & AUDIT
# ──────────────────────────────────────────────────────────────

class Notification(Base):
    """User notification"""
    __tablename__ = "notifications"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    type = Column(String(50), nullable=False)  # "new_matches", "application_status", "followup_reminder"
    title = Column(String(255))
    body = Column(Text)
    action_url = Column(String(500))
    
    read = Column(Boolean, default=False)
    read_at = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_notif_user_read', 'user_id', 'read'),
    )
    
    # Relationships
    user = relationship("User", back_populates="notifications")


class AuditLog(Base):
    """Audit trail for security & honesty tracking"""
    __tablename__ = "audit_logs"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True)
    
    action = Column(String(100), nullable=False)  # "cv_upload", "resume_tailored", "application_submitted"
    resource_type = Column(String(50))  # "resume", "match", "application"
    resource_id = Column(String(36))
    details = Column(JSON, default={})
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_audit_user_action', 'user_id', 'action'),
    )
    
    # Relationships
    user = relationship("User", back_populates="audit_logs")
