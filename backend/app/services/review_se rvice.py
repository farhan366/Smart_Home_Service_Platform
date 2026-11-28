"""Module 3 [Farhan]: Multi-criteria ratings, qualitative feedback, provider replies & aggregate recalculation."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Booking,
    BookingStatus,
    ProviderProfile,
    Review,
    ServiceEngagementLog,
    User,
)
from app.schemas.review import ProviderReviewsResponse, RatingSummary, ReviewCreate, ReviewRead


def review_loader():
    return (
        selectinload(Review.customer),
        selectinload(Review.provider).selectinload(ProviderProfile.user),
        selectinload(Review.booking).selectinload(Booking.category),
    )


def serialize_review(r: Review) -> ReviewRead:
    cat = r.booking.category if r.booking else None
    return ReviewRead(
        id=r.id,
        booking_id=r.booking_id,
        customer_id=r.customer_id,
        customer_name=r.customer.full_name if r.customer else "Customer",
        provider_id=r.provider_id,
        provider_name=r.provider.user.full_name if (r.provider and r.provider.user) else "Technician",
        provider_headline=r.provider.headline if r.provider else None,
        category_name=cat.name if cat else None,
        rating=r.rating,
        punctuality_rating=r.punctuality_rating,
        technical_skill_rating=r.technical_skill_rating,
        professionalism_rating=r.professionalism_rating,
        comment=r.comment,
        provider_reply=r.provider_reply,
        provider_replied_at=r.provider_replied_at,
        created_at=r.created_at,
    )


def recompute_provider_rating(db: Session, provider_id: int) -> None:
    """Keep ProviderProfile.avg_rating and rating_count synchronized with actual Review records."""
    profile = db.get(ProviderProfile, provider_id)
    if profile is None:
        return
    avg_val, cnt = db.execute(
        select(func.avg(Review.rating), func.count(Review.id)).where(Review.provider_id == provider_id)
    ).one()
    if cnt and avg_val is not None:
        profile.avg_rating = Decimal(str(avg_val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        profile.rating_count = int(cnt)
    else:
        profile.avg_rating = Decimal("0.00")
        profile.rating_count = 0


def build_summary(reviews: list[Review]) -> RatingSummary:
    n = len(reviews)
    dist = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
    if n == 0:
        return RatingSummary(
            rating_count=0,
            avg_overall=0.0,
            avg_punctuality=0.0,
            avg_technical_skill=0.0,
            avg_professionalism=0.0,
            distribution=dist,
        )
    for r in reviews:
        if r.rating in dist:
            dist[r.rating] += 1
    return RatingSummary(
        rating_count=n,
        avg_overall=round(sum(r.rating for r in reviews) / n, 2),
        avg_punctuality=round(sum(r.punctuality_rating for r in reviews) / n, 2),
        avg_technical_skill=round(sum(r.technical_skill_rating for r in reviews) / n, 2),
        avg_professionalism=round(sum(r.professionalism_rating for r in reviews) / n, 2),
        distribution=dist,
    )


def create_review(db: Session, customer: User, payload: ReviewCreate) -> ReviewRead:
    booking = db.scalar(
        select(Booking)
        .where(Booking.id == payload.booking_id, Booking.customer_id == customer.id)
        .options(selectinload(Booking.review), selectinload(Booking.category))
    )
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found")
    if booking.status != BookingStatus.COMPLETED:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You can only rate and review a job after it is marked completed"
        )
    if booking.review is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already submitted a review for this booking")

    overall = payload.rating
    if overall is None:
        avg_sub = (payload.punctuality_rating + payload.technical_skill_rating + payload.professionalism_rating) / 3.0
        overall = max(1, min(5, int(round(avg_sub))))

    review = Review(
        booking_id=booking.id,
        customer_id=customer.id,
        provider_id=booking.provider_id,
        rating=overall,
        punctuality_rating=payload.punctuality_rating,
        technical_skill_rating=payload.technical_skill_rating,
        professionalism_rating=payload.professionalism_rating,
        comment=payload.comment,
    )
    db.add(review)
    db.flush()
    recompute_provider_rating(db, booking.provider_id)
    db.add(
        ServiceEngagementLog(
            customer_id=customer.id,
            provider_id=booking.provider_id,
            category_id=booking.category_id,
            booking_id=booking.id,
            event_type="reviewed",
            summary=f"Rated {overall}/5 (punctuality {payload.punctuality_rating}, skill {payload.technical_skill_rating}, professionalism {payload.professionalism_rating})",
        )
    )
    db.commit()

    loaded = db.scalar(select(Review).where(Review.id == review.id).options(*review_loader()))
    return serialize_review(loaded)


def provider_reviews(db: Session, provider_id: int) -> ProviderReviewsResponse:
    if db.get(ProviderProfile, provider_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider not found")
    rows = db.scalars(
        select(Review)
        .where(Review.provider_id == provider_id)
        .order_by(Review.created_at.desc())
        .options(*review_loader())
    ).all()
    return ProviderReviewsResponse(
        provider_id=provider_id,
        summary=build_summary(list(rows)),
        reviews=[serialize_review(r) for r in rows],
    )


def reply_to_review(db: Session, provider_user: User, review_id: int, reply_text: str) -> ReviewRead:
    profile = db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == provider_user.id))
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider profile not found")
    review = db.scalar(
        select(Review)
        .where(Review.id == review_id, Review.provider_id == profile.id)
        .options(*review_loader())
    )
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
    review.provider_reply = reply_text
    review.provider_replied_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(review)
    loaded = db.scalar(select(Review).where(Review.id == review.id).options(*review_loader()))
    return serialize_review(loaded)
