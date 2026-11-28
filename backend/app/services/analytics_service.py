"""Module 3 [Nupur]: Admin Macro-Level Analytics (Area Demand, Category Volumes, Response Latency, Commissions)."""
from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models import (
    ACTIVE_BOOKING_STATUSES,
    OPEN_DISPUTE_STATUSES,
    Booking,
    BookingStatus,
    Dispute,
    DisputeStatus,
    ProviderDocument,
    ProviderProfile,
    Review,
    ServiceCategory,
    User,
    UserRole,
    VerificationStatus,
)
from app.schemas.analytics import (
    AdminAnalyticsOverview,
    AdminProviderSummary,
    AreaDemandPoint,
    CategoryVolumePoint,
    DisputeAnalyticsSummary,
    DisputeCategoryCount,
    LatencyBucket,
    MonthlyEarningPoint,
    PlatformKPIs,
    ProviderLatencyRow,
    ResponseLatencyReport,
    StatusCount,
)
from app.services.booking_service import aware, local_tz, money

ZERO = Decimal("0.00")


def _month_start(d: date) -> date:
    return d.replace(day=1)


def _add_months(d: date, n: int) -> date:
    idx = d.year * 12 + (d.month - 1) + n
    return date(idx // 12, idx % 12 + 1, 1)


def _booking_latency_minutes(b: Booking) -> float | None:
    """Minutes from booking placement to the provider's first quotation or provider-action event."""
    created = aware(b.created_at)
    if created is None:
        return None
    candidates = []
    for q in b.quotations or []:
        if q.created_at:
            candidates.append(aware(q.created_at))
    if not candidates:
        for ev in b.events or []:
            if ev.actor_role == "provider" and ev.created_at:
                candidates.append(aware(ev.created_at))
    if not candidates:
        return None
    first_resp = min(candidates)
    diff = (first_resp - created).total_seconds() / 60.0
    if diff < 0:
        return None
    return round(diff, 1)


def platform_overview(db: Session, days: int = 180) -> AdminAnalyticsOverview:
    tz = local_tz()
    today = datetime.now(tz).date()
    since = datetime.now(tz) - timedelta(days=days)

    bookings = db.scalars(
        select(Booking)
        .where(Booking.created_at >= since)
        .options(
            selectinload(Booking.category).selectinload(ServiceCategory.parent),
            selectinload(Booking.provider).selectinload(ProviderProfile.user),
            selectinload(Booking.quotations),
            selectinload(Booking.events),
        )
    ).all()

    total_bookings = len(bookings)
    completed_list = [b for b in bookings if b.status == BookingStatus.COMPLETED]
    active_list = [b for b in bookings if b.status in ACTIVE_BOOKING_STATUSES]
    cancelled_list = [b for b in bookings if b.status == BookingStatus.CANCELLED]
    disputed_list = [b for b in bookings if b.status == BookingStatus.DISPUTED]

    # Settled revenue comes from completed bookings (or disputed ones that still carry settlement values)
    settled = [b for b in bookings if b.final_amount is not None]
    total_gmv = money(sum((b.final_amount or ZERO for b in settled), ZERO))
    total_commission = money(sum((b.platform_fee or ZERO for b in settled), ZERO))
    completion_rate = round((len(completed_list) / total_bookings) * 100, 1) if total_bookings else 0.0

    # 1. Area-wise demand
    area_map: dict[str, dict] = defaultdict(lambda: {"bookings": 0, "completed": 0, "disputed": 0, "gmv": ZERO, "comm": ZERO})
    for b in bookings:
        area = (b.service_area or "Unspecified").strip()
        row = area_map[area]
        row["bookings"] += 1
        if b.status == BookingStatus.COMPLETED:
            row["completed"] += 1
        elif b.status == BookingStatus.DISPUTED:
            row["disputed"] += 1
        if b.final_amount is not None:
            row["gmv"] += b.final_amount
            row["comm"] += b.platform_fee or ZERO

    area_demand = sorted(
        [
            AreaDemandPoint(
                area=area,
                bookings=v["bookings"],
                completed=v["completed"],
                disputed=v["disputed"],
                gmv=money(v["gmv"]),
                commission=money(v["comm"]),
            )
            for area, v in area_map.items()
        ],
        key=lambda x: (-x.bookings, -float(x.gmv)),
    )

    # 2. Category order volumes
    cat_map: dict[tuple[int | None, str, str | None], dict] = defaultdict(
        lambda: {"bookings": 0, "completed": 0, "gmv": ZERO, "comm": ZERO}
    )
    for b in bookings:
        cat = b.category
        key = (cat.id, cat.name, cat.parent.name if cat.parent else None) if cat else (None, "Uncategorized", None)
        row = cat_map[key]
        row["bookings"] += 1
        if b.status == BookingStatus.COMPLETED:
            row["completed"] += 1
        if b.final_amount is not None:
            row["gmv"] += b.final_amount
            row["comm"] += b.platform_fee or ZERO

    category_volumes = sorted(
        [
            CategoryVolumePoint(
                category_id=k[0],
                category_name=k[1],
                parent_name=k[2],
                bookings=v["bookings"],
                completed=v["completed"],
                gmv=money(v["gmv"]),
                commission=money(v["comm"]),
                share_pct=round((v["bookings"] / total_bookings) * 100, 1) if total_bookings else 0.0,
            )
            for k, v in cat_map.items()
        ],
        key=lambda x: (-x.bookings, -float(x.gmv)),
    )

    # 3. Monthly commission earnings (last 6 months)
    first_month = _add_months(_month_start(today), -5)
    months = [_add_months(first_month, i) for i in range(6)]
    month_map: dict[date, dict] = {
        m: {"bookings": 0, "completed": 0, "gmv": ZERO, "comm": ZERO, "net": ZERO} for m in months
    }
    for b in bookings:
        ref_dt = aware(b.completed_at or b.scheduled_start or b.created_at).astimezone(tz).date()
        m_key = _month_start(ref_dt)
        if m_key in month_map:
            month_map[m_key]["bookings"] += 1
            if b.status == BookingStatus.COMPLETED:
                month_map[m_key]["completed"] += 1
            if b.final_amount is not None:
                month_map[m_key]["gmv"] += b.final_amount
                month_map[m_key]["comm"] += b.platform_fee or ZERO
                month_map[m_key]["net"] += b.net_amount or ZERO

    monthly_earnings = [
        MonthlyEarningPoint(
            month=m.strftime("%Y-%m"),
            label=m.strftime("%b %Y"),
            bookings=month_map[m]["bookings"],
            completed=month_map[m]["completed"],
            gmv=money(month_map[m]["gmv"]),
            commission=money(month_map[m]["comm"]),
            net_payout=money(month_map[m]["net"]),
        )
        for m in months
    ]

    # 4. Technician response latencies
    all_latencies: list[float] = []
    provider_latencies: dict[int, list[float]] = defaultdict(list)
    provider_objs: dict[int, ProviderProfile] = {}

    for b in bookings:
        lat = _booking_latency_minutes(b)
        if lat is not None:
            all_latencies.append(lat)
            provider_latencies[b.provider_id].append(lat)
            if b.provider:
                provider_objs[b.provider_id] = b.provider

    avg_lat = round(statistics.mean(all_latencies), 1) if all_latencies else 0.0
    med_lat = round(statistics.median(all_latencies), 1) if all_latencies else 0.0
    sla_60 = round((sum(1 for x in all_latencies if x <= 60.0) / len(all_latencies)) * 100, 1) if all_latencies else 0.0

    buckets = [
        LatencyBucket(label="< 15 min", count=sum(1 for x in all_latencies if x < 15)),
        LatencyBucket(label="15–30 min", count=sum(1 for x in all_latencies if 15 <= x < 30)),
        LatencyBucket(label="30–60 min", count=sum(1 for x in all_latencies if 30 <= x <= 60)),
        LatencyBucket(label="1–3 hrs", count=sum(1 for x in all_latencies if 60 < x <= 180)),
        LatencyBucket(label="3+ hrs", count=sum(1 for x in all_latencies if x > 180)),
    ]

    by_provider = sorted(
        [
            ProviderLatencyRow(
                provider_id=pid,
                full_name=provider_objs[pid].user.full_name if (pid in provider_objs and provider_objs[pid].user) else f"Provider #{pid}",
                headline=provider_objs[pid].headline if pid in provider_objs else None,
                jobs_quoted=len(vals),
                avg_latency_minutes=round(statistics.mean(vals), 1),
                min_latency_minutes=round(min(vals), 1),
                max_latency_minutes=round(max(vals), 1),
                avg_rating=float(provider_objs[pid].avg_rating) if pid in provider_objs else 0.0,
                completed_jobs=provider_objs[pid].completed_jobs if pid in provider_objs else 0,
            )
            for pid, vals in provider_latencies.items()
        ],
        key=lambda r: r.avg_latency_minutes,
    )

    # 5. Disputes summary & platform counts
    disputes = db.scalars(select(Dispute)).all()
    dispute_cat_counts: dict[str, int] = defaultdict(int)
    for d in disputes:
        dispute_cat_counts[d.category.value] += 1

    open_disputes_cnt = sum(1 for d in disputes if d.status in OPEN_DISPUTE_STATUSES)
    dispute_summary = DisputeAnalyticsSummary(
        total=len(disputes),
        open=sum(1 for d in disputes if d.status == DisputeStatus.OPEN),
        under_review=sum(1 for d in disputes if d.status in (DisputeStatus.UNDER_REVIEW, DisputeStatus.AWAITING_INFO)),
        resolved=sum(1 for d in disputes if d.status in (DisputeStatus.RESOLVED_REFUND, DisputeStatus.RESOLVED_REWORK)),
        rejected=sum(1 for d in disputes if d.status == DisputeStatus.REJECTED),
        by_category=[
            DisputeCategoryCount(category=k, count=v)
            for k, v in sorted(dispute_cat_counts.items(), key=lambda x: -x[1])
        ],
    )

    active_customers = db.scalar(
        select(func.count(User.id)).where(User.role == UserRole.CUSTOMER, User.is_active.is_(True))
    ) or 0
    active_providers = db.scalar(
        select(func.count(ProviderProfile.id)).join(User, User.id == ProviderProfile.user_id).where(User.is_active.is_(True))
    ) or 0
    verified_providers = db.scalar(
        select(func.count(ProviderProfile.id)).where(ProviderProfile.is_credential_verified.is_(True))
    ) or 0
    pending_docs = db.scalar(
        select(func.count(ProviderDocument.id)).where(ProviderDocument.status == VerificationStatus.PENDING)
    ) or 0
    avg_platform_rating = db.scalar(select(func.avg(Review.rating)))
    avg_platform_rating_f = round(float(avg_platform_rating), 2) if avg_platform_rating is not None else 0.0

    status_counts: dict[str, int] = defaultdict(int)
    for b in bookings:
        status_counts[b.status.value] += 1
    status_breakdown = [StatusCount(status=k, count=v) for k, v in status_counts.items()]

    return AdminAnalyticsOverview(
        window_days=days,
        kpis=PlatformKPIs(
            total_bookings=total_bookings,
            completed_bookings=len(completed_list),
            active_bookings=len(active_list),
            cancelled_bookings=len(cancelled_list),
            disputed_bookings=len(disputed_list),
            completion_rate_pct=completion_rate,
            total_gmv=total_gmv,
            total_commission=total_commission,
            commission_rate_pct=settings.PLATFORM_COMMISSION_PERCENT,
            avg_response_latency_minutes=avg_lat,
            median_response_latency_minutes=med_lat,
            active_customers=int(active_customers),
            active_providers=int(active_providers),
            verified_providers=int(verified_providers),
            open_disputes=open_disputes_cnt,
            pending_documents=int(pending_docs),
            avg_platform_rating=avg_platform_rating_f,
        ),
        area_demand=area_demand,
        category_volumes=category_volumes,
        monthly_earnings=monthly_earnings,
        response_latencies=ResponseLatencyReport(
            overall_avg_minutes=avg_lat,
            overall_median_minutes=med_lat,
            sla_under_60m_pct=sla_60,
            sample_size=len(all_latencies),
            buckets=buckets,
            by_provider=by_provider,
        ),
        dispute_summary=dispute_summary,
        status_breakdown=status_breakdown,
    )


def admin_provider_list(db: Session) -> list[AdminProviderSummary]:
    profiles = db.scalars(
        select(ProviderProfile)
        .options(selectinload(ProviderProfile.user), selectinload(ProviderProfile.documents))
        .order_by(ProviderProfile.id)
    ).all()
    out = []
    for p in profiles:
        docs = list(p.documents or [])
        out.append(
            AdminProviderSummary(
                id=p.id,
                user_id=p.user_id,
                full_name=p.user.full_name if p.user else f"Provider #{p.id}",
                email=p.user.email if p.user else "",
                phone=p.user.phone if p.user else None,
                headline=p.headline,
                is_contact_verified=p.is_contact_verified,
                is_credential_verified=p.is_credential_verified,
                avg_rating=float(p.avg_rating),
                rating_count=p.rating_count,
                completed_jobs=p.completed_jobs,
                pending_documents=sum(1 for d in docs if d.status == VerificationStatus.PENDING),
                approved_documents=sum(1 for d in docs if d.status == VerificationStatus.APPROVED),
            )
        )
    return out
