"""
Job Search API routes (Phase 2)
- GET /api/jobs/search (search across all sources)
- GET /api/jobs/trending (trending jobs)
- GET /api/jobs/{id} (job details)
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
import logging

from database import get_db
from database.models import Job
from schemas import JobResponse
from utils.auth import optional_user
from services.job_scraper import job_scraper

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


# ──────────────────────────────────────────────────────────────
# SEARCH JOBS
# ──────────────────────────────────────────────────────────────

@router.get("/search")
async def search_jobs(
    q: str = Query("", description="Search query (skills, title, company)"),
    source: str = Query("all", description="Job source: all, remoteok, hackernews, weworkremotely"),
    db: Session = Depends(get_db)
):
    """
    Search for jobs across all sources.
    
    Args:
        q: Search query
        source: Filter by source
        db: Database session
    
    Returns:
        List of matching jobs
    """
    
    if not q or len(q) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Search query must be at least 2 characters"
        )
    
    try:
        query_lower = q.lower()
        
        # Build database query
        jobs_query = db.query(Job)
        
        # Filter by source if specified
        if source != "all":
            jobs_query = jobs_query.filter(Job.source.has(name=source))
        
        # Search in title, company, and description
        jobs_query = jobs_query.filter(
            (Job.title.ilike(f"%{q}%")) |
            (Job.company.ilike(f"%{q}%")) |
            (Job.description.ilike(f"%{q}%"))
        )
        
        # Order by recent
        jobs_query = jobs_query.order_by(desc(Job.posted_at))
        
        jobs = jobs_query.limit(50).all()
        
        logger.info(f"✓ Search: '{q}' returned {len(jobs)} results")
        
        return {
            "query": q,
            "source": source,
            "count": len(jobs),
            "jobs": [JobResponse.from_orm(j).dict() for j in jobs]
        }
    
    except Exception as e:
        logger.error(f"✗ Job search failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Search failed"
        )


# ──────────────────────────────────────────────────────────────
# TRENDING JOBS
# ──────────────────────────────────────────────────────────────

@router.get("/trending")
async def get_trending_jobs(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Get trending/recent jobs.
    
    Args:
        limit: Number of jobs to return
        db: Database session
    
    Returns:
        List of recent jobs
    """
    
    try:
        jobs = db.query(Job).order_by(
            desc(Job.first_detected_at)
        ).limit(limit).all()
        
        return {
            "count": len(jobs),
            "jobs": [JobResponse.from_orm(j).dict() for j in jobs]
        }
    
    except Exception as e:
        logger.error(f"✗ Trending jobs failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch trending jobs"
        )


# ──────────────────────────────────────────────────────────────
# GET SINGLE JOB
# ──────────────────────────────────────────────────────────────

@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    db: Session = Depends(get_db)
):
    """
    Get job details by ID.
    
    Args:
        job_id: Job ID
        db: Database session
    
    Returns:
        JobResponse with full details
    """
    
    job = db.query(Job).filter(Job.id == job_id).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found"
        )
    
    return JobResponse.from_orm(job)


# ──────────────────────────────────────────────────────────────
# FORCE JOB REFRESH (Admin endpoint, for testing)
# ──────────────────────────────────────────────────────────────

@router.post("/admin/refresh")
async def refresh_jobs(
    current_user: dict = Depends(optional_user),
    db: Session = Depends(get_db)
):
    """
    Manually trigger job refresh from all sources.
    For testing and admin purposes.
    """
    
    # In production, add proper admin check
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized"
        )
    
    logger.info(f"⚡ Manual job refresh triggered by {current_user['email']}")
    
    try:
        # Fetch jobs
        jobs = await job_scraper.fetch_all()
        
        # Store in database
        import hashlib
        stored_count = 0
        
        for job_data in jobs:
            job_hash = hashlib.md5(
                f"{job_data.get('title', '')}{job_data.get('company', '')}{job_data.get('location', '')}".encode()
            ).hexdigest()
            
            existing = db.query(Job).filter(Job.job_hash == job_hash).first()
            if not existing:
                from database.models import JobSource
                
                source_name = job_data.get("source", "unknown")
                source = db.query(JobSource).filter(JobSource.name == source_name).first()
                
                if not source:
                    source = JobSource(name=source_name, enabled=True)
                    db.add(source)
                    db.flush()
                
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
                    job_hash=job_hash
                )
                db.add(new_job)
                stored_count += 1
        
        db.commit()
        
        logger.info(f"✓ Refresh complete: {len(jobs)} fetched, {stored_count} new jobs stored")
        
        return {
            "message": "Job refresh complete",
            "total_fetched": len(jobs),
            "new_stored": stored_count
        }
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Job refresh failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Refresh failed: {str(e)}"
        )
