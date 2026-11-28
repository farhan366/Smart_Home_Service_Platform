"""Module 3 [Farhan]: Multi-criteria Ratings & Reviews API."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_customer, require_provider
from app.db.session import get_db
from app.models import ProviderProfile, Review, User, UserRole
from app.schemas.review import ProviderReviewsResponse, ReviewCreate, ReviewRead, ReviewReplyIn
from app.services import review_service as rs

router = APIRouter(prefix="/reviews", tags=["Reviews & Ratings"])


@router.post("", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
def submit_review(
    payload: ReviewCreate, user: User = Depends(require_customer), db: Session = Depends(get_db)
):
    return rs.create_review(db, user, payload)


@router.get("/provider/{provider_id}", response_model=ProviderReviewsResponse)
def list_provider_reviews(provider_id: int, db: Session = Depends(get_db)):
    return rs.provider_reviews(db, provider_id)


@router.get("/booking/{booking_id}", response_model=ReviewRead)
def get_booking_review(
    booking_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    review = db.scalar(select(Review).where(Review.booking_id == booking_id).options(*rs.review_loader()))
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No review submitted for this booking yet")
    allowed = (
        user.role == UserRole.ADMIN
        or review.customer_id == user.id
        or (review.provider and review.provider.user_id == user.id)
    )
    if not allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not authorised to view this review")
    return rs.serialize_review(review)


@router.get("/me", response_model=ProviderReviewsResponse | list[ReviewRead])
def my_reviews(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == UserRole.PROVIDER:
        profile = db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == user.id))
        if profile is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider profile not found")
        return rs.provider_reviews(db, profile.id)
    rows = db.scalars(
        select(Review)
        .where(Review.customer_id == user.id)
        .order_by(Review.created_at.desc())
        .options(*rs.review_loader())
    ).all()
    return [rs.serialize_review(r) for r in rows]


@router.post("/{review_id}/reply", response_model=ReviewRead)
def reply_review(
    review_id: int,
    payload: ReviewReplyIn,
    user: User = Depends(require_provider),
    db: Session = Depends(get_db),
):
    return rs.reply_to_review(db, user, review_id, payload.reply)
