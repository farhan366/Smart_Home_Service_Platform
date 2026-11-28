from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class HybridSignalBreakdown(BaseModel):
    collaborative: float      # 0..1 Cosine Similarity CF
    content_based: float      # 0..1 TF-IDF Cosine Similarity CB
    frequency: float          # 0..1 Maintenance due-cycle urgency
    seasonal: float           # 0..1 Seasonal trigger relevance


class TopProviderSuggestion(BaseModel):
    provider_id: int
    full_name: str
    headline: str | None = None
    avg_rating: Decimal
    rating_count: int
    base_hourly_rate: Decimal
    is_credential_verified: bool
    matched_area: str | None = None


class RecommendationItem(BaseModel):
    rank: int
    category_id: int
    category_name: str
    parent_name: str | None = None
    slug: str
    hybrid_score: float       # 0..100
    urgency: str              # overdue | due_soon | seasonal_pick | cross_service | proactive
    signals: HybridSignalBreakdown
    reasons: list[str]
    recommended_cycle_days: int
    days_since_last: int | None = None
    last_booked_at: datetime | None = None
    top_provider: TopProviderSuggestion | None = None


class CrossServicePattern(BaseModel):
    source_category_id: int
    source_category_name: str
    target_category_id: int
    target_category_name: str
    cosine_similarity: float  # 0..1
    co_occurrence_households: int
    insight: str


class RecommenderMetadata(BaseModel):
    algorithm: str
    mode: str                 # personalized_hybrid | cold_start_hybrid | seasonal_public
    active_season: str
    active_season_label: str
    evaluated_month: int
    customer_area: str | None = None
    users_in_matrix: int
    categories_in_matrix: int
    weights: HybridSignalBreakdown


class RecommendationsResponse(BaseModel):
    metadata: RecommenderMetadata
    recommendations: list[RecommendationItem]
    cross_service_patterns: list[CrossServicePattern]
