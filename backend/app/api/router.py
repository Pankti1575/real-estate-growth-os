"""Mounts every module's router under /api/v1. Add one line per new module."""

from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.projects.router import router as projects_router
from app.modules.tenants.router import router as tenants_router
from app.modules.users.router import router as users_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(tenants_router)
api_router.include_router(users_router)
api_router.include_router(projects_router)
