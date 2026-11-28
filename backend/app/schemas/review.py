from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class ReviewCreate(BaseModel):
    booking_id: int
    rating: int | None = Field(default=None, ge=1, le=5, description="Overall 1-5; auto-averaged if omitted")
    punctuality_rating: int = Field(ge=1, le=5)
    technical_skill_rating: int = Field(ge=1, le=5)
    professionalism_rating: int = Field(ge=1, le=5)
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1500)] | None = None


class ReviewReplyIn(BaseModel):
    reply: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]


class ReviewRead(BaseModel):
    id: int
    booking_id: int
    customer_id: int
    customer_name: str
    provider_id: int
    provider_name: str
    provider_headline: str | None = None
    category_name: str | None = None
    rating: int
    punctuality_rating: int
    technical_skill_rating: int
    professionalism_rating: int
    comment: str | None = None
    provider_reply: str | None = None
    provider_replied_at: datetime | None = None
    created_at: datetime


class RatingSummary(BaseModel):
    rating_count: int
    avg_overall: float
    avg_punctuality: float
    avg_technical_skill: float
    avg_professionalism: float
    distribution: dict[int, int]  # {5: n, 4: n, 3: n, 2: n, 1: n}


class ProviderReviewsResponse(BaseModel):
    provider_id: int
    summary: RatingSummary
    reviews: list[ReviewRead]
