"""
Talivra — AI Career Agent
Main FastAPI application setup
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging
import os
import sys

# Add backend directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import settings
from database import init_db, get_db
from api import register_routes
from services.background_scheduler import start_scheduler, stop_scheduler


# ──────────────────────────────────────────────────────────────
# LOGGING SETUP
# ──────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────
# FASTAPI APP
# ──────────────────────────────────────────────────────────────

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered job search and application copilot",
)

# Register all API routes
register_routes(app)


# ──────────────────────────────────────────────────────────────
# MIDDLEWARE
# ──────────────────────────────────────────────────────────────

# CORS configuration - allow frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──────────────────────────────────────────────────────────────
# STARTUP & SHUTDOWN
# ──────────────────────────────────────────────────────────────

@app.on_event("startup")
async def startup_event():
    """Initialize database and background jobs on startup"""
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    try:
        init_db()
        logger.info("✓ Database initialized")

        # Start background scheduler for 3-hour job scan cycle
        start_scheduler()
    except Exception as e:
        logger.error(f"✗ Startup failed: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info(f"Shutting down {settings.APP_NAME}")
    stop_scheduler()


# ──────────────────────────────────────────────────────────────
# HEALTH CHECK
# ──────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "debug": settings.DEBUG
    }


# ──────────────────────────────────────────────────────────────
# ERROR HANDLERS
# ──────────────────────────────────────────────────────────────

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions"""
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"}
    )


# ──────────────────────────────────────────────────────────────
# API ROUTES (TO BE IMPLEMENTED)
# ──────────────────────────────────────────────────────────────

# Auth routes (Phase 1)
# - POST /api/auth/register
# - POST /api/auth/login
# - POST /api/auth/logout
# - GET /api/auth/me

# Profile routes (Phase 1)
# - GET /api/profile
# - PUT /api/profile
# - GET /api/profile/preferences
# - PUT /api/profile/preferences

# Resume routes (Phase 1)
# - POST /api/resumes (upload + parse)
# - GET /api/resumes (list)
# - GET /api/resumes/{id}
# - PUT /api/resumes/{id}/primary
# - DELETE /api/resumes/{id}

# Job routes (Phase 2)
# - GET /api/jobs/search
# - GET /api/jobs/trending
# - GET /api/jobs/{id}

# Match routes (Phase 3)
# - GET /api/matches (pending queue)
# - GET /api/matches/{id}
# - POST /api/matches/{id}/approve
# - POST /api/matches/{id}/skip

# Application routes (Phase 4)
# - GET /api/applications
# - GET /api/applications/{id}
# - POST /api/applications/{id}/status
# - GET /api/applications/{id}/history


# ──────────────────────────────────────────────────────────────
# ROOT ENDPOINT
# ──────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/health"
    }


# ──────────────────────────────────────────────────────────────
# RUN APP
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
