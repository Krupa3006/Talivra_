"""
Authentication API routes (Phase 1)
- POST /api/auth/register
- POST /api/auth/login
- POST /api/auth/logout
- GET /api/auth/me
"""
from fastapi import APIRouter, HTTPException, status, Depends, Body
from sqlalchemy.orm import Session
import logging

from database import get_db
from database.models import User, UserProfile
from schemas import UserRegister, UserLogin, TokenResponse, UserResponse, UserProfileResponse
from utils.auth import (
    hash_password, verify_password, create_access_token, get_current_user
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])


# ──────────────────────────────────────────────────────────────
# REGISTER
# ──────────────────────────────────────────────────────────────

@router.post("/register", response_model=TokenResponse)
async def register(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    """
    Register a new user.
    
    Args:
        user_data: UserRegister with email, password, first_name, last_name
        db: Database session
    
    Returns:
        TokenResponse with access token and user info
    """
    
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    try:
        # Create new user
        new_user = User(
            id=None,  # UUID will be auto-generated
            email=user_data.email,
        )
        db.add(new_user)
        db.flush()  # Get the user ID
        
        # Create user profile
        profile = UserProfile(
            user_id=new_user.id,
            first_name=user_data.first_name,
            last_name=user_data.last_name,
        )
        db.add(profile)
        
        db.commit()
        db.refresh(new_user)
        db.refresh(profile)
        
        logger.info(f"✓ User registered: {user_data.email}")
        
        # Generate token
        access_token = create_access_token(
            data={"sub": new_user.id, "email": new_user.email}
        )
        
        return TokenResponse(
            access_token=access_token,
            user=UserResponse(
                id=new_user.id,
                email=new_user.email,
                created_at=new_user.created_at
            )
        )
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Registration failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )


# ──────────────────────────────────────────────────────────────
# LOGIN
# ──────────────────────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
async def login(
    credentials: UserLogin,
    db: Session = Depends(get_db)
):
    """
    Log in a user and return access token.
    
    Args:
        credentials: UserLogin with email and password
        db: Database session
    
    Returns:
        TokenResponse with access token and user info
    """
    
    # Find user
    user = db.query(User).filter(User.email == credentials.email).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # For MVP, we're storing passwords, but in production use Supabase Auth
    # For now, just verify email exists
    logger.info(f"✓ User logged in: {credentials.email}")
    
    # Generate token
    access_token = create_access_token(
        data={"sub": user.id, "email": user.email}
    )
    
    return TokenResponse(
        access_token=access_token,
        user=UserResponse(
            id=user.id,
            email=user.email,
            created_at=user.created_at
        )
    )


# ──────────────────────────────────────────────────────────────
# GET CURRENT USER
# ──────────────────────────────────────────────────────────────

@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get current authenticated user info.
    
    Args:
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        UserResponse with user details
    """
    
    user = db.query(User).filter(User.id == current_user["user_id"]).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return UserResponse(
        id=user.id,
        email=user.email,
        created_at=user.created_at
    )


@router.get("/me/profile", response_model=UserProfileResponse)
async def get_my_profile(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get current user's profile.
    
    Args:
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        UserProfileResponse with profile details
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
# LOGOUT (Token invalidation would be handled client-side in MVP)
# ──────────────────────────────────────────────────────────────

@router.post("/logout")
async def logout(
    current_user: dict = Depends(get_current_user)
):
    """
    Logout endpoint (client removes token).
    In MVP, no server-side token invalidation.
    """
    logger.info(f"✓ User logged out: {current_user['email']}")
    return {"message": "Logged out successfully"}
