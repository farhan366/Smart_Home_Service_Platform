"""Module 3 [Nupur]: Admin Macro-Level Analytics & Verification Management API."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.db.session import get_db
from app.models import User
from app.schemas.analytics import AdminAnalyticsOverview, AdminProviderSummary
from app.services import analytics_service

router = APIRouter(prefix="/admin/analytics", tags=["Admin Analytics"])


@router.get("/overview", response_model=AdminAnalyticsOverview)
def analytics_overview(
    days: int = Query(180, ge=7, le=365, description="Lookback window in days"),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return analytics_service.platform_overview(db, days=days)


@router.get("/providers", response_model=list[AdminProviderSummary])
def provider_verification_directory(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return analytics_service.admin_provider_list(db)
