"""Aggregate v1 API router."""

from fastapi import APIRouter

from app.api.routes import (
    engagements,
    evaluation,
    jobs,
    notifications,
    profiles,
    reference,
    reports,
)


api_router = APIRouter()
api_router.include_router(reference.router)
api_router.include_router(profiles.router)
api_router.include_router(jobs.router)
api_router.include_router(engagements.router)
api_router.include_router(notifications.router)
api_router.include_router(reports.router)
api_router.include_router(evaluation.router)
