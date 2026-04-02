"""
Application Tracking API routes (Phase 5)
- GET /api/applications (tracker dashboard)
- GET /api/applications/{id} (single application)
- PUT /api/applications/{id}/status (update status)
- POST /api/applications/{id}/notes (add notes)
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime
from typing import Optional
import logging

from database import get_db
from database.models import Application, ApplicationStatus
from schemas import ApplicationResponse, ApplicationUpdateStatus
from utils.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/applications", tags=["applications"])


# ──────────────────────────────────────────────────────────────
# GET APPLICATION TRACKER (Dashboard)
# ──────────────────────────────────────────────────────────────

@router.get("")
async def get_applications(
    current_user: dict = Depends(get_current_user),
    status_filter: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """
    Get user's applications (tracker view).
    Can filter by status (applied, interviewing, offered, rejected, etc).
    
    Args:
        current_user: Current user from JWT
        status_filter: Optional status filter
        limit: Max results
        offset: Pagination offset
        db: Database session
    
    Returns:
        List of ApplicationResponse
    """
    
    try:
        query = db.query(Application).filter(
            Application.user_id == current_user["user_id"]
        )
        
        if status_filter:
            query = query.filter(Application.status == status_filter)
        
        # Get total count
        total = query.count()
        
        # Get results (sorted by recent first)
        applications = query.order_by(
            desc(Application.applied_at)
        ).offset(offset).limit(limit).all()
        
        return {
            "total": total,
            "count": len(applications),
            "offset": offset,
            "limit": limit,
            "applications": [ApplicationResponse.from_orm(a).dict() for a in applications]
        }
    
    except Exception as e:
        logger.error(f"✗ Failed to fetch applications: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch applications"
        )


# ──────────────────────────────────────────────────────────────
# GET SINGLE APPLICATION
# ──────────────────────────────────────────────────────────────

@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get single application details.
    
    Args:
        application_id: Application ID
        current_user: Current user from JWT
        db: Database session
    
    Returns:
        ApplicationResponse with full details
    """
    
    application = db.query(Application).filter(
        Application.id == application_id,
        Application.user_id == current_user["user_id"]
    ).first()
    
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found"
        )
    
    return ApplicationResponse.from_orm(application)


# ──────────────────────────────────────────────────────────────
# UPDATE APPLICATION STATUS
# ──────────────────────────────────────────────────────────────

@router.put("/{application_id}/status")
async def update_application_status(
    application_id: str,
    update_data: ApplicationUpdateStatus,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update application status (interviewing, offered, rejected, etc).
    
    Args:
        application_id: Application ID
        update_data: Status update with optional notes
        current_user: Current user from JWT
        db: Database session
    
    Returns:
        Updated ApplicationResponse
    """
    
    # Validate status
    valid_statuses = [s.value for s in ApplicationStatus]
    if update_data.status not in valid_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
        )
    
    application = db.query(Application).filter(
        Application.id == application_id,
        Application.user_id == current_user["user_id"]
    ).first()
    
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found"
        )
    
    try:
        application.status = update_data.status
        application.status_updated_at = datetime.utcnow()
        
        if update_data.responded_at:
            application.responded_at = update_data.responded_at
        
        if update_data.notes:
            application.notes = update_data.notes
        
        db.commit()
        db.refresh(application)
        
        logger.info(f"✓ Application status updated: {application_id} → {update_data.status}")
        
        return ApplicationResponse.from_orm(application)
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Status update failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update status"
        )


# ──────────────────────────────────────────────────────────────
# ADD NOTES TO APPLICATION
# ──────────────────────────────────────────────────────────────

@router.post("/{application_id}/notes")
async def add_application_notes(
    application_id: str,
    note_data: dict,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Add or update notes on an application.
    
    Args:
        application_id: Application ID
        note_data: {"notes": "User notes"}
        current_user: Current user from JWT
        db: Database session
    
    Returns:
        Confirmation message
    """
    
    application = db.query(Application).filter(
        Application.id == application_id,
        Application.user_id == current_user["user_id"]
    ).first()
    
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found"
        )
    
    try:
        notes = note_data.get("notes", "")
        application.notes = notes
        db.commit()
        
        logger.info(f"✓ Notes added to application: {application_id}")
        
        return {"message": "Notes saved"}
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Failed to add notes: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save notes"
        )


# ──────────────────────────────────────────────────────────────
# DASHBOARD STATS
# ──────────────────────────────────────────────────────────────

@router.get("/stats/summary")
async def get_application_stats(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get application statistics for dashboard.
    
    Args:
        current_user: Current user from JWT
        db: Database session
    
    Returns:
        Stats object with counts by status
    """
    
    try:
        total = db.query(Application).filter(
            Application.user_id == current_user["user_id"]
        ).count()
        
        applied = db.query(Application).filter(
            Application.user_id == current_user["user_id"],
            Application.status == ApplicationStatus.APPLIED.value
        ).count()
        
        interviewing = db.query(Application).filter(
            Application.user_id == current_user["user_id"],
            Application.status == ApplicationStatus.INTERVIEWED.value
        ).count()
        
        offered = db.query(Application).filter(
            Application.user_id == current_user["user_id"],
            Application.status == ApplicationStatus.OFFERED.value
        ).count()
        
        rejected = db.query(Application).filter(
            Application.user_id == current_user["user_id"],
            Application.status == ApplicationStatus.REJECTED.value
        ).count()
        
        # Calculate response rate (interviewed + offered vs total)
        response_count = interviewing + offered
        response_rate = (response_count / total * 100) if total > 0 else 0
        
        return {
            "total_applications": total,
            "applied": applied,
            "interviewing": interviewing,
            "offered": offered,
            "rejected": rejected,
            "response_rate_percent": round(response_rate, 1)
        }
    
    except Exception as e:
        logger.error(f"✗ Failed to fetch stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch stats"
        )
