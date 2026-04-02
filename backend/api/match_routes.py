"""
Match & Approval Queue API routes (Phase 3-4)
- GET /api/matches (approval queue - pending matches)
- GET /api/matches/{id} (match details with CV & cover letter)
- POST /api/matches/{id}/approve (approve and apply)
- POST /api/matches/{id}/skip (skip match)
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime
import logging

from database import get_db
from database.models import Match, MatchStatus, Application, TailoredResume, CoverLetter
from schemas import MatchResponse, ApprovalQueueResponse, TailoredResumeResponse, CoverLetterResponse
from utils.auth import get_current_user
from services.ai_service import ai_service
from services.honesty_checker import honesty_checker

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/matches", tags=["matches"])


# ──────────────────────────────────────────────────────────────
# GET APPROVAL QUEUE (Pending matches)
# ──────────────────────────────────────────────────────────────

@router.get("", response_model=list[MatchResponse])
async def get_pending_matches(
    current_user: dict = Depends(get_current_user),
    status_filter: str = Query("pending", description="Filter by status: pending, approved, applied, skipped"),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Get pending matches (approval queue) for current user.
    Sorted by priority score (best matches first).
    
    Args:
        current_user: Current user from JWT
        status_filter: Filter by match status
        limit: Max number to return
        db: Database session
    
    Returns:
        List of MatchResponse
    """
    
    try:
        matches = db.query(Match).filter(
            Match.user_id == current_user["user_id"],
            Match.status == status_filter
        ).order_by(
            desc(Match.priority_score)  # Best matches first
        ).limit(limit).all()
        
        return [MatchResponse.from_orm(m) for m in matches]
    
    except Exception as e:
        logger.error(f"✗ Failed to fetch matches: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch matches"
        )


# ──────────────────────────────────────────────────────────────
# GET SINGLE MATCH WITH TAILORED CV & COVER LETTER
# ──────────────────────────────────────────────────────────────

@router.get("/{match_id}")
async def get_match_details(
    match_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get full match details including:
    - Job info
    - Original resume
    - Tailored resume with diff
    - Generated cover letter
    - Honesty check status
    
    Args:
        match_id: Match ID
        current_user: Current user from JWT
        db: Database session
    
    Returns:
        ApprovalQueueResponse with all details
    """
    
    match = db.query(Match).filter(
        Match.id == match_id,
        Match.user_id == current_user["user_id"]
    ).first()
    
    if not match:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found"
        )
    
    # Get or generate tailored resume
    tailored = match.tailored_resume
    if not tailored:
        # Generate on-demand if not already done
        try:
            tailored = await _generate_tailored_resume(match, db)
        except Exception as e:
            logger.error(f"Failed to generate tailored resume: {e}")
            tailored = None
    
    # Get cover letter
    cover_letter = match.cover_letter
    if not cover_letter:
        try:
            cover_letter = await _generate_cover_letter(match, db)
        except Exception as e:
            logger.error(f"Failed to generate cover letter: {e}")
            cover_letter = None
    
    return ApprovalQueueResponse(
        match=MatchResponse.from_orm(match),
        tailored_resume=TailoredResumeResponse.from_orm(tailored) if tailored else None,
        cover_letter=CoverLetterResponse.from_orm(cover_letter) if cover_letter else None
    )


# ──────────────────────────────────────────────────────────────
# APPROVE & SUBMIT APPLICATION
# ──────────────────────────────────────────────────────────────

@router.post("/{match_id}/approve")
async def approve_and_apply(
    match_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Approve a match and submit application.
    
    Steps:
    1. Verify match and generate tailored CV if needed
    2. Generate cover letter if needed
    3. Create application record
    4. Return submission instructions
    
    Args:
        match_id: Match ID to approve
        current_user: Current user from JWT
        db: Database session
    
    Returns:
        Submission instructions (URL or email draft)
    """
    
    match = db.query(Match).filter(
        Match.id == match_id,
        Match.user_id == current_user["user_id"]
    ).first()
    
    if not match:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found"
        )
    
    if match.status != MatchStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Match is already {match.status}"
        )
    
    try:
        # Ensure tailored resume exists
        if not match.tailored_resume:
            tailored = await _generate_tailored_resume(match, db)
        else:
            tailored = match.tailored_resume
        
        # Ensure cover letter exists
        if not match.cover_letter:
            cover_letter = await _generate_cover_letter(match, db)
        else:
            cover_letter = match.cover_letter
        
        # Determine submission type
        job_url = match.job.url
        submission_type = "direct_url"  # Default: send user to job application page
        
        # Create application record
        application = Application(
            match_id=match.id,
            user_id=current_user["user_id"],
            job_id=match.job_id,
            tailored_resume_id=tailored.id if tailored else None,
            cover_letter_id=cover_letter.id if cover_letter else None,
            submission_type=submission_type,
            submission_url=job_url if submission_type == "direct_url" else None,
            status="applied",
            applied_at=datetime.utcnow()
        )
        
        # Update match status
        match.status = MatchStatus.APPLIED.value
        
        db.add(application)
        db.commit()
        
        logger.info(f"✓ Application submitted: {match_id} for user {current_user['email']}")
        
        return {
            "message": "Application ready!",
            "submission_type": submission_type,
            "job_title": match.job.title,
            "company": match.job.company,
            "apply_url": job_url,
            "instructions": f"Click the link above to apply to {match.job.company}. "
                          f"Your tailored resume and cover letter are ready to use.",
            "application_id": application.id
        }
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Application submission failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit application"
        )


# ──────────────────────────────────────────────────────────────
# SKIP MATCH
# ──────────────────────────────────────────────────────────────

@router.post("/{match_id}/skip")
async def skip_match(
    match_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Skip/dismiss a match.
    
    Args:
        match_id: Match ID to skip
        current_user: Current user from JWT
        db: Database session
    
    Returns:
        Confirmation message
    """
    
    match = db.query(Match).filter(
        Match.id == match_id,
        Match.user_id == current_user["user_id"]
    ).first()
    
    if not match:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found"
        )
    
    try:
        match.status = MatchStatus.SKIPPED.value
        db.commit()
        
        logger.info(f"✓ Match skipped: {match_id} by user {current_user['email']}")
        
        return {"message": "Match skipped"}
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Skip match failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to skip match"
        )


# ──────────────────────────────────────────────────────────────
# INTERNAL HELPERS
# ──────────────────────────────────────────────────────────────

async def _generate_tailored_resume(match, db: Session) -> TailoredResume:
    """Generate tailored resume for a match"""
    
    if not match.job:
        return None
    
    resume = match.job.matches[0].user.resumes[0] if match.job.matches else None
    if not resume:
        return None
    
    parsed_resume = resume.parsed_data
    job_desc = match.job.description
    
    # Tailor with AI
    result = await ai_service.tailor_resume(parsed_resume, job_desc)
    
    # Check honesty
    honesty_result = honesty_checker.check_tailored_cv(
        parsed_resume,
        result["tailored_text"],
        job_desc
    )
    
    # Create record
    tailored = TailoredResume(
        match_id=match.id,
        resume_id=resume.id,
        original_content=f"{parsed_resume['name']}\n{parsed_resume['email']}\n...",
        tailored_content=result["tailored_text"],
        diff_json={"sections": []},  # TODO: implement diff generation
        honesty_check_status=honesty_result["status"],
        honesty_notes="; ".join(honesty_result.get("issues", []))
    )
    
    db.add(tailored)
    db.commit()
    db.refresh(tailored)
    
    return tailored


async def _generate_cover_letter(match, db: Session) -> CoverLetter:
    """Generate cover letter for a match"""
    
    if not match.job:
        return None
    
    resume = match.job.matches[0].user.resumes[0] if match.job.matches else None
    if not resume:
        return None
    
    parsed_resume = resume.parsed_data
    
    # Generate with AI
    result = await ai_service.generate_cover_letter(
        parsed_resume,
        match.job.description,
        match.job.company
    )
    
    # Create record
    cover_letter = CoverLetter(
        match_id=match.id,
        company_name=match.job.company,
        content=result["cover_letter"],
        tone="professional"
    )
    
    db.add(cover_letter)
    db.commit()
    db.refresh(cover_letter)
    
    return cover_letter
