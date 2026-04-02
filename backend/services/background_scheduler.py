"""
Background Scheduler
Runs periodic tasks:
- 3-hour job scan cycle
- Job matching for all users
- Notification generation
"""
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Optional
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.orm import Session

from config import settings
from database import SessionLocal
from database.models import (
    User, Resume, Job, JobSource, Match, Notification, MatchStatus
)
from services.job_scraper import job_scraper
from services.matching_engine import matching_engine
from services.ai_service import ai_service

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler = BackgroundScheduler()


# ──────────────────────────────────────────────────────────────
# MAIN SCHEDULED TASKS
# ──────────────────────────────────────────────────────────────

def scan_and_match_jobs():
    """
    Main 3-hour scan cycle:
    1. Fetch jobs from all sources
    2. Deduplicate and store
    3. For each user, calculate matches
    4. Generate tailored CVs for high-match jobs
    5. Create notifications
    """
    
    logger.info("=" * 60)
    logger.info("🚀 Starting job scan cycle...")
    logger.info("=" * 60)
    
    db = SessionLocal()
    
    try:
        # Step 1: Fetch jobs
        logger.info("📥 Fetching jobs from all sources...")
        jobs = asyncio.run(job_scraper.fetch_all())
        logger.info(f"✓ Fetched {len(jobs)} unique jobs")
        
        if not jobs:
            logger.warning("No jobs fetched. Skipping match cycle.")
            return
        
        # Step 2: Store jobs and get job IDs
        stored_jobs = _store_jobs(db, jobs)
        logger.info(f"✓ Stored {len(stored_jobs)} jobs in database")
        
        # Step 3: Match for each user
        users = db.query(User).all()
        logger.info(f"📊 Matching for {len(users)} users...")
        
        match_count = 0
        notification_count = 0
        
        for user in users:
            # Get user's primary resume
            primary_resume = db.query(Resume).filter(
                Resume.user_id == user.id,
                Resume.is_primary == True
            ).first()
            
            if not primary_resume:
                logger.debug(f"User {user.email} has no primary resume. Skipping.")
                continue
            
            # Get user preferences
            profile = user.profile
            user_prefs = {
                "preferred_roles": profile.preferred_roles or [],
                "preferred_locations": profile.preferred_locations or [],
                "work_authorization": profile.work_authorization or "ANY",
            } if profile else {}
            
            # Process each job
            for job_data in stored_jobs:
                job_id = job_data["id"]
                
                # Check if match already exists
                existing_match = db.query(Match).filter(
                    Match.user_id == user.id,
                    Match.job_id == job_id
                ).first()
                
                if existing_match:
                    continue  # Already processed
                
                # Calculate match score
                parsed_resume = primary_resume.parsed_data
                match_score, match_reason, details = matching_engine.calculate_match(
                    parsed_resume,
                    job_data,
                    user_prefs
                )
                
                # Skip low-match jobs
                if match_score < matching_engine.MIN_MATCH_SCORE:
                    continue
                
                # Calculate freshness
                freshness_score, freshness_label, early_signal = matching_engine.calculate_freshness(job_data)
                
                # Calculate priority
                priority = matching_engine.calculate_priority(match_score, freshness_score)
                
                # Create match record
                match = Match(
                    user_id=user.id,
                    job_id=job_id,
                    match_score=match_score,
                    match_reason=match_reason,
                    freshness_score=freshness_score,
                    freshness_label=freshness_label,
                    early_signal=early_signal,
                    priority_score=priority,
                    status=MatchStatus.PENDING.value
                )
                
                db.add(match)
                match_count += 1
            
            db.commit()
            
            # Step 4: Create notification for this user if they have new matches
            new_matches = db.query(Match).filter(
                Match.user_id == user.id,
                Match.status == MatchStatus.PENDING.value,
                Match.created_at >= datetime.utcnow() - timedelta(minutes=10)  # Created just now
            ).count()
            
            if new_matches > 0:
                notification = Notification(
                    user_id=user.id,
                    type="new_matches",
                    title=f"🔥 {new_matches} new job match{'es' if new_matches > 1 else ''}",
                    body=f"{new_matches} job{'s' if new_matches > 1 else ''} just matched your profile. "
                         f"Review them in your approval queue.",
                    action_url="/dashboard/matches",
                    read=False
                )
                db.add(notification)
                notification_count += 1
        
        db.commit()
        logger.info(f"✓ Created {match_count} matches and {notification_count} notifications")
        
        logger.info("=" * 60)
        logger.info("✅ Job scan cycle complete!")
        logger.info("=" * 60)
    
    except Exception as e:
        logger.error(f"❌ Job scan cycle failed: {e}", exc_info=True)
        db.rollback()
    
    finally:
        db.close()


# ──────────────────────────────────────────────────────────────
# HELPER FUNCTIONS
# ──────────────────────────────────────────────────────────────

def _store_jobs(db: Session, jobs: list) -> list:
    """
    Store fetched jobs in database.
    Updates existing jobs, creates new ones.
    
    Args:
        db: Database session
        jobs: List of raw job dictionaries
    
    Returns:
        List of stored job objects with IDs
    """
    import hashlib
    
    stored = []
    
    for job_data in jobs:
        # Generate job hash for deduplication
        job_hash = hashlib.md5(
            f"{job_data.get('title', '')}{job_data.get('company', '')}{job_data.get('location', '')}".encode()
        ).hexdigest()
        
        # Check if job already exists
        existing = db.query(Job).filter(Job.job_hash == job_hash).first()
        
        if existing:
            # Update if new info available
            if job_data.get("applicant_count"):
                existing.applicant_count = job_data["applicant_count"]
            db.commit()
            stored.append({"id": existing.id, **job_data})
            continue
        
        # Get or create source
        source_name = job_data.get("source", "unknown")
        source = db.query(JobSource).filter(
            JobSource.name == source_name
        ).first()
        
        if not source:
            source = JobSource(name=source_name, enabled=True)
            db.add(source)
            db.flush()
        
        # Create new job
        new_job = Job(
            source_id=source.id,
            external_id=job_data.get("external_id"),
            title=job_data.get("title", ""),
            company=job_data.get("company", ""),
            location=job_data.get("location"),
            job_type=job_data.get("job_type"),
            description=job_data.get("description"),
            url=job_data.get("url", ""),
            posted_at=job_data.get("posted_at"),
            salary_min=job_data.get("salary_min"),
            salary_max=job_data.get("salary_max"),
            currency=job_data.get("currency", "USD"),
            applicant_count=job_data.get("applicant_count"),
            job_hash=job_hash
        )
        
        db.add(new_job)
        db.flush()
        
        stored.append({"id": new_job.id, **job_data})
    
    db.commit()
    return stored


# ──────────────────────────────────────────────────────────────
# SCHEDULER MANAGEMENT
# ──────────────────────────────────────────────────────────────

def start_scheduler():
    """
    Start the background scheduler.
    Call this once at app startup.
    """
    
    if settings.ENABLE_JOB_SCHEDULER is False:
        logger.warning("Job scheduler is disabled (ENABLE_JOB_SCHEDULER=False)")
        return
    
    if scheduler.running:
        logger.warning("Scheduler already running")
        return
    
    try:
        # Add 3-hour job scan
        interval_hours = settings.JOB_SCAN_INTERVAL_HOURS or 3
        
        scheduler.add_job(
            scan_and_match_jobs,
            trigger=IntervalTrigger(hours=interval_hours),
            id="job_scan_cycle",
            name="3-Hour Job Scan & Match Cycle",
            replace_existing=True,
            max_instances=1  # Prevent concurrent executions
        )
        
        scheduler.start()
        
        logger.info(f"✓ Background scheduler started (3-hour interval)")
        logger.info(f"  Next job scan: {scheduler.get_job('job_scan_cycle').next_run_time}")
    
    except Exception as e:
        logger.error(f"Failed to start scheduler: {e}")


def stop_scheduler():
    """
    Stop the background scheduler.
    Call this on app shutdown.
    """
    if scheduler.running:
        scheduler.shutdown()
        logger.info("✓ Background scheduler stopped")


def trigger_job_scan_now():
    """
    Manually trigger the job scan cycle immediately.
    Useful for testing or manual trigger.
    """
    logger.info("⚡ Manual job scan triggered")
    try:
        scan_and_match_jobs()
    except Exception as e:
        logger.error(f"Manual job scan failed: {e}")
