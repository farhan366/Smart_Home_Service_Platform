from decimal import Decimal

from pydantic import BaseModel


class PlatformKPIs(BaseModel):
    total_bookings: int
    completed_bookings: int
    active_bookings: int
    cancelled_bookings: int
    disputed_bookings: int
    completion_rate_pct: float
    total_gmv: Decimal
    total_commission: Decimal
    commission_rate_pct: float
    avg_response_latency_minutes: float
    median_response_latency_minutes: float
    active_customers: int
    active_providers: int
    verified_providers: int
    open_disputes: int
    pending_documents: int
    avg_platform_rating: float


class AreaDemandPoint(BaseModel):
    area: str
    bookings: int
    completed: int
    disputed: int
    gmv: Decimal
    commission: Decimal


class CategoryVolumePoint(BaseModel):
    category_id: int | None
    category_name: str
    parent_name: str | None
    bookings: int
    completed: int
    gmv: Decimal
    commission: Decimal
    share_pct: float


class MonthlyEarningPoint(BaseModel):
    month: str
    label: str
    bookings: int
    completed: int
    gmv: Decimal
    commission: Decimal
    net_payout: Decimal


class LatencyBucket(BaseModel):
    label: str
    count: int


class ProviderLatencyRow(BaseModel):
    provider_id: int
    full_name: str
    headline: str | None
    jobs_quoted: int
    avg_latency_minutes: float
    min_latency_minutes: float
    max_latency_minutes: float
    avg_rating: float
    completed_jobs: int


class ResponseLatencyReport(BaseModel):
    overall_avg_minutes: float
    overall_median_minutes: float
    sla_under_60m_pct: float
    sample_size: int
    buckets: list[LatencyBucket]
    by_provider: list[ProviderLatencyRow]


class DisputeCategoryCount(BaseModel):
    category: str
    count: int


class DisputeAnalyticsSummary(BaseModel):
    total: int
    open: int
    under_review: int
    resolved: int
    rejected: int
    by_category: list[DisputeCategoryCount]


class StatusCount(BaseModel):
    status: str
    count: int


class AdminAnalyticsOverview(BaseModel):
    window_days: int
    kpis: PlatformKPIs
    area_demand: list[AreaDemandPoint]
    category_volumes: list[CategoryVolumePoint]
    monthly_earnings: list[MonthlyEarningPoint]
    response_latencies: ResponseLatencyReport
    dispute_summary: DisputeAnalyticsSummary
    status_breakdown: list[StatusCount]


class AdminProviderSummary(BaseModel):
    id: int
    user_id: int
    full_name: str
    email: str
    phone: str | None
    headline: str | None
    is_contact_verified: bool
    is_credential_verified: bool
    avg_rating: float
    rating_count: int
    completed_jobs: int
    pending_documents: int
    approved_documents: int
