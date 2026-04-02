"""
Resume API routes (Phase 1)
- POST /api/resumes (upload + parse)
- GET /api/resumes (list)
- GET /api/resumes/{id} (get one)
- PUT /api/resumes/{id}/primary (set as primary)
- DELETE /api/resumes/{id}
"""
from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File
from sqlalchemy.orm import Session
import logging
import hashlib
from pathlib import Path
import shutil

from database import get_db
from database.models import Resume, UserProfile
from schemas import ResumeResponse, ResumeListResponse
from utils.auth import get_current_user
from services.ai_service import ai_service
from config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


# ──────────────────────────────────────────────────────────────
# UPLOAD & PARSE RESUME
# ──────────────────────────────────────────────────────────────

@router.post("", response_model=ResumeResponse)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Upload and parse a resume/CV.
    
    Args:
        file: Resume file (PDF, DOCX, or TXT)
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        ResumeResponse with parsed data
    """
    
    # Validate file type
    allowed_extensions = {".pdf", ".docx", ".txt", ".doc"}
    file_ext = Path(file.filename).suffix.lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type {file_ext} not allowed. Use PDF, DOCX, or TXT."
        )
    
    try:
        # Read file content
        content = await file.read()
        
        # Calculate file hash (for deduplication)
        file_hash = hashlib.sha256(content).hexdigest()
        
        # Check if this exact file was already uploaded
        existing = db.query(Resume).filter(
            Resume.user_id == current_user["user_id"],
            Resume.file_hash == file_hash
        ).first()
        
        if existing:
            logger.info(f"Resume already uploaded by user {current_user['email']}")
            return ResumeResponse.from_orm(existing)
        
        # Extract text from file
        resume_text = extract_resume_text(content, file_ext)
        
        if not resume_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Could not extract text from file"
            )
        
        # Parse with AI
        parsed_data = await ai_service.parse_resume(resume_text)
        
        # Save file to upload directory
        upload_dir = Path(settings.UPLOAD_DIR)
        upload_dir.mkdir(exist_ok=True)
        
        file_path = upload_dir / f"{current_user['user_id']}_{hashlib.md5(content).hexdigest()}{file_ext}"
        
        with open(file_path, "wb") as f:
            f.write(content)
        
        # Save to database
        resume = Resume(
            user_id=current_user["user_id"],
            filename=file.filename,
            file_path=str(file_path),
            file_hash=file_hash,
            parsed_data=parsed_data.dict(),
            is_primary=False  # User can set primary later
        )
        
        db.add(resume)
        db.commit()
        db.refresh(resume)
        
        # Update user profile's resume_updated_at
        profile = db.query(UserProfile).filter(
            UserProfile.user_id == current_user["user_id"]
        ).first()
        
        if profile:
            from datetime import datetime
            profile.resume_updated_at = datetime.utcnow()
            db.commit()
        
        logger.info(f"✓ Resume uploaded and parsed: {file.filename} for user {current_user['email']}")
        
        return ResumeResponse.from_orm(resume)
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Resume upload failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Resume upload failed: {str(e)}"
        )


# ──────────────────────────────────────────────────────────────
# LIST ALL RESUMES FOR USER
# ──────────────────────────────────────────────────────────────

@router.get("", response_model=list[ResumeListResponse])
async def list_resumes(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all resumes for current user.
    
    Args:
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        List of ResumeListResponse
    """
    
    resumes = db.query(Resume).filter(
        Resume.user_id == current_user["user_id"]
    ).order_by(Resume.created_at.desc()).all()
    
    return [ResumeListResponse.from_orm(r) for r in resumes]


# ──────────────────────────────────────────────────────────────
# GET SINGLE RESUME
# ──────────────────────────────────────────────────────────────

@router.get("/{resume_id}", response_model=ResumeResponse)
async def get_resume(
    resume_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get a single resume by ID.
    
    Args:
        resume_id: Resume ID
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        ResumeResponse
    """
    
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user["user_id"]
    ).first()
    
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    
    return ResumeResponse.from_orm(resume)


# ──────────────────────────────────────────────────────────────
# SET PRIMARY RESUME
# ──────────────────────────────────────────────────────────────

@router.put("/{resume_id}/primary")
async def set_primary_resume(
    resume_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Set a resume as the primary/default one.
    
    Args:
        resume_id: Resume ID to set as primary
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        Message confirming update
    """
    
    # Find the resume
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user["user_id"]
    ).first()
    
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    
    try:
        # Set all other resumes as non-primary
        db.query(Resume).filter(
            Resume.user_id == current_user["user_id"]
        ).update({Resume.is_primary: False})
        
        # Set this one as primary
        resume.is_primary = True
        db.commit()
        
        logger.info(f"✓ Primary resume set: {resume_id} for user {current_user['email']}")
        
        return {"message": "Resume set as primary"}
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Set primary resume failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to set primary resume"
        )


# ──────────────────────────────────────────────────────────────
# DELETE RESUME
# ──────────────────────────────────────────────────────────────

@router.delete("/{resume_id}")
async def delete_resume(
    resume_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a resume.
    
    Args:
        resume_id: Resume ID to delete
        current_user: Current user from JWT token
        db: Database session
    
    Returns:
        Message confirming deletion
    """
    
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user["user_id"]
    ).first()
    
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    
    try:
        # Delete file from disk
        if resume.file_path and Path(resume.file_path).exists():
            Path(resume.file_path).unlink()
        
        # Delete from database
        db.delete(resume)
        db.commit()
        
        logger.info(f"✓ Resume deleted: {resume_id} for user {current_user['email']}")
        
        return {"message": "Resume deleted"}
    
    except Exception as e:
        db.rollback()
        logger.error(f"✗ Resume deletion failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Resume deletion failed"
        )


# ──────────────────────────────────────────────────────────────
# HELPER FUNCTIONS
# ──────────────────────────────────────────────────────────────

def extract_resume_text(content: bytes, file_ext: str) -> str:
    """
    Extract text from resume file.
    
    Args:
        content: File binary content
        file_ext: File extension
    
    Returns:
        Extracted text
    """
    
    try:
        if file_ext == ".txt":
            return content.decode("utf-8", errors="ignore")
        
        elif file_ext == ".pdf":
            import pdfplumber
            import tempfile
            import os
            
            # Save to temp file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                tmp.write(content)
                tmp_path = tmp.name
            
            try:
                text = ""
                with pdfplumber.open(tmp_path) as pdf:
                    for page in pdf.pages:
                        text += page.extract_text() or ""
                return text
            finally:
                os.unlink(tmp_path)
        
        elif file_ext in {".docx", ".doc"}:
            from docx import Document
            import tempfile
            import os
            
            with tempfile.NamedTemporaryFile(delete=False, suffix=file_ext) as tmp:
                tmp.write(content)
                tmp_path = tmp.name
            
            try:
                doc = Document(tmp_path)
                text = "\n".join([p.text for p in doc.paragraphs])
                return text
            finally:
                os.unlink(tmp_path)
    
    except Exception as e:
        logger.error(f"Text extraction failed: {e}")
        return ""
