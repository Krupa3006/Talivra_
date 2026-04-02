"""
API Routes Module
Centralized registration of all API routes.
"""
from fastapi import FastAPI

from api import (
    auth_routes,
    profile_routes,
    resume_routes,
    job_routes,
    match_routes,
    application_routes
)


def register_routes(app: FastAPI):
    """
    Register all API routes with the FastAPI app.

    Usage:
        from api import register_routes
        register_routes(app)
    """

    # Phase 1: Auth & Profile
    app.include_router(auth_routes.router)
    app.include_router(profile_routes.router)

    # Phase 1: Resume Management
    app.include_router(resume_routes.router)

    # Phase 2: Job Search (internal, not for direct user search)
    app.include_router(job_routes.router)

    # Phase 3-4: Matching & Approval Queue
    app.include_router(match_routes.router)

    # Phase 5: Application Tracking
    app.include_router(application_routes.router)

    # TODO: Notification routes
