"""Aggregate v1 API router."""

from fastapi import APIRouter

from app.api.routes import (
    auth,
    engagements,
    evaluation,
    intelligence,
    jobs,
    notifications,
    preferences,
    profiles,
    projects,
    reference,
    reports,
)


api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(reference.router)
api_router.include_router(profiles.router)
api_router.include_router(jobs.router)
api_router.include_router(projects.router)
api_router.include_router(engagements.router)
api_router.include_router(preferences.router)
api_router.include_router(intelligence.router)
api_router.include_router(notifications.router)
api_router.include_router(reports.router)
api_router.include_router(evaluation.router)
