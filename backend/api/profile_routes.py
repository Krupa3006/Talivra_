"""
Profile API routes (Phase 1)
- GET /api/profile
- PUT /api/profile
- GET /api/profile/preferences
- PUT /api/profile/preferences
"""
from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy.orm import Session
import logging

from database import get_db
from database.models import UserProfile
from schemas import UserProfileResponse, UserProfileUpdate, UserPreferencesUpdate
from utils.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/profile", tags=["profile"])


# ──────────────────────────────────────────────────────────────
# GET PROFILE
# ──────────────────────────────────────────────────────────────

@router.get("", response_model=UserProfileResponse)
async def get_profile(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get user's profile.
    
    Args:
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        UserProfileResponse with all profile details
    """
    
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user["user_id"]
    ).first()
    
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found"
        )
    
    return UserProfileResponse.from_orm(profile)


# ──────────────────────────────────────────────────────────────
# UPDATE PROFILE (Basic info)
# ──────────────────────────────────────────────────────────────

@router.put("", response_model=UserProfileResponse)
async def update_profile(
    profile_data: UserProfileUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update user's profile information.
    
    Args:
        profile_data: Profile fields to update
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        Updated UserProfileResponse
    """
    
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user["user_id"]
    ).first()
    
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found"
        )
    
    try:
        # Update only provided fields
        update_data = profile_data.dict(exclude_unset=True)
        
        for field, value in update_data.items():
            if value is not None:
                setattr(profile, field, value)
        
        db.commit()
        db.refresh(profile)
        
        logger.info(f"✓ Profile updated for user: {current_user['email']}")
        
        return UserProfileResponse.from_orm(profile)
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Profile update failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Profile update failed"
        )


# ──────────────────────────────────────────────────────────────
# GET PREFERENCES
# ──────────────────────────────────────────────────────────────

@router.get("/preferences")
async def get_preferences(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get user's job preferences.
    
    Args:
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        Object with preferred_roles, preferred_locations, work_authorization
    """
    
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user["user_id"]
    ).first()
    
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found"
        )
    
    return {
        "preferred_roles": profile.preferred_roles or [],
        "preferred_locations": profile.preferred_locations or [],
        "work_authorization": profile.work_authorization or "ANY"
    }


# ──────────────────────────────────────────────────────────────
# UPDATE PREFERENCES
# ──────────────────────────────────────────────────────────────

@router.put("/preferences")
async def update_preferences(
    prefs_data: UserPreferencesUpdate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update user's job preferences.
    
    Args:
        prefs_data: Preferences to update
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        Updated preferences object
    """
    
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user["user_id"]
    ).first()
    
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found"
        )
    
    try:
        profile.preferred_roles = prefs_data.preferred_roles or []
        profile.preferred_locations = prefs_data.preferred_locations or []
        profile.work_authorization = prefs_data.work_authorization
        
        db.commit()
        db.refresh(profile)
        
        logger.info(f"✓ Preferences updated for user: {current_user['email']}")
        
        return {
            "preferred_roles": profile.preferred_roles,
            "preferred_locations": profile.preferred_locations,
            "work_authorization": profile.work_authorization
        }
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Preferences update failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Preferences update failed"
        )
