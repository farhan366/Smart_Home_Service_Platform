"""Module 3 [Farhan]: Proactive Hybrid AI Service Recommendations API."""
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_optional_user, require_customer
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas.recommendation import RecommendationsResponse
from app.services import recommender_service

router = APIRouter(prefix="/recommendations", tags=["AI Recommendations"])

SeasonChoice = Literal["pre_summer", "monsoon", "post_monsoon", "winter"]


@router.get("/me", response_model=RecommendationsResponse)
def my_recommendations(
    limit: int = Query(6, ge=1, le=12),
    month: int | None = Query(None, ge=1, le=12, description="Optional month override (1-12) for seasonal simulation"),
    season: SeasonChoice | None = Query(None, description="Optional season override for demo/simulation"),
    user: User = Depends(require_customer),
    db: Session = Depends(get_db),
):
    return recommender_service.generate_recommendations(
        db, customer=user, limit=limit, month=month, season_override=season
    )


@router.get("/seasonal", response_model=RecommendationsResponse)
def public_seasonal_recommendations(
    limit: int = Query(4, ge=1, le=12),
    month: int | None = Query(None, ge=1, le=12),
    season: SeasonChoice | None = Query(None),
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    customer = viewer if (viewer and viewer.role == UserRole.CUSTOMER) else None
    return recommender_service.generate_recommendations(
        db, customer=customer, limit=limit, month=month, season_override=season
    )
