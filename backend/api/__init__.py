"""
API Routes Module
Centralized registration of all API routes.
"""
from fastapi import FastAPI

from api import auth_routes, profile_routes, resume_routes


def register_routes(app: FastAPI):
    """
    Register all API routes with the FastAPI app.
    
    Usage:
        from api import register_routes
        register_routes(app)
    """
    
    # Auth routes
    app.include_router(auth_routes.router)
    
    # Profile routes
    app.include_router(profile_routes.router)
    
    # Resume routes
    app.include_router(resume_routes.router)
    
    # More routes to be added:
    # - Job search routes
    # - Matching routes
    # - Application tracking routes
    # - Notification routes
