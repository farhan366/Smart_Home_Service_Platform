"""Module 3 [Farhan]: Hybrid AI Recommendation Engine.

Combines four signals using Scikit-Learn (TF-IDF + Cosine Similarity):
  1. Collaborative Filtering (User-User + Item-Item Cosine Similarity over household interactions)
  2. Content-Based Filtering (TF-IDF Cosine Similarity over service domain descriptions & tags)
  3. Historical Maintenance Frequency (Elapsed time vs. recommended household maintenance cycle)
  4. Seasonal Triggers (Dhaka climate calendar: Pre-Summer, Monsoon, Post-Monsoon, Winter)
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from decimal import Decimal

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Address,
    Booking,
    BookingStatus,
    ProviderProfile,
    Review,
    ServiceCategory,
    ServiceEngagementLog,
    User,
)
from app.schemas.recommendation import (
    CrossServicePattern,
    HybridSignalBreakdown,
    RecommendationItem,
    RecommendationsResponse,
    RecommenderMetadata,
    TopProviderSuggestion,
)
from app.services import geo
from app.services.booking_service import aware, local_tz, utcnow
from app.services.catalog_service import related_category_ids
from app.services.provider_service import profile_loader

# Hybrid weights for personalized mode
WEIGHTS_PERSONALIZED = {
    "collaborative": 0.30,
    "content_based": 0.25,
    "frequency": 0.25,
    "seasonal": 0.20,
}

# Fallback weights when a brand-new customer has zero past interactions
WEIGHTS_COLD_START = {
    "collaborative": 0.20,
    "content_based": 0.15,
    "frequency": 0.10,
    "seasonal": 0.55,
}

# Evidence-based residential maintenance cycles (days) + semantic feature descriptors for TF-IDF
SERVICE_KNOWLEDGE: dict[str, dict] = {
    "AC Servicing": {
        "cycle_days": 120,
        "tags": "air conditioner cooling hvac split ac gas refill filter cleaning summer heat electrical appliance tune-up",
        "seasons": {"pre_summer": 1.00, "monsoon": 0.72, "post_monsoon": 0.45, "winter": 0.20},
        "season_reason": {
            "pre_summer": "Pre-summer heatwave trigger — AC jet-wash & gas check prevents mid-summer breakdown",
            "monsoon": "High humidity increases AC filter clog & water-drip risk",
        },
    },
    "Wiring & Fittings": {
        "cycle_days": 180,
        "tags": "electrical wiring circuit breaker switchboard voltage safety load surge fan installation power",
        "seasons": {"pre_summer": 0.85, "monsoon": 0.75, "post_monsoon": 0.50, "winter": 0.55},
        "season_reason": {
            "pre_summer": "Rising AC & fan power loads require circuit breaker and wiring safety check",
            "monsoon": "Monsoon moisture increases short-circuit and earthing hazards",
        },
    },
    "Appliance Repair": {
        "cycle_days": 180,
        "tags": "refrigerator fridge washing machine microwave oven geyser water heater kitchen appliance electrical repair",
        "seasons": {"pre_summer": 0.70, "monsoon": 0.60, "post_monsoon": 0.55, "winter": 0.95},
        "season_reason": {
            "winter": "Winter peak for water heater (geyser), room heater & oven servicing",
            "pre_summer": "Ensure refrigerator cooling coils & compressor are ready for summer heat",
        },
    },
    "CCTV & Security": {
        "cycle_days": 240,
        "tags": "cctv camera security surveillance smart lock home monitoring wiring electrical safety",
        "seasons": {"pre_summer": 0.45, "monsoon": 0.55, "post_monsoon": 0.65, "winter": 0.70},
        "season_reason": {
            "winter": "Peak holiday travel season — verify home CCTV cameras & backup recording",
        },
    },
    "Generator & IPS": {
        "cycle_days": 150,
        "tags": "ips inverter battery backup generator power outage load shedding electrical summer",
        "seasons": {"pre_summer": 0.92, "monsoon": 0.65, "post_monsoon": 0.40, "winter": 0.35},
        "season_reason": {
            "pre_summer": "Pre-summer load-shedding prep — IPS battery water & inverter load check recommended",
        },
    },
    "Leak Repair": {
        "cycle_days": 150,
        "tags": "plumbing pipe leak water tap seepage bathroom kitchen dampness monsoon sanitary repair",
        "seasons": {"pre_summer": 0.50, "monsoon": 0.96, "post_monsoon": 0.60, "winter": 0.50},
        "season_reason": {
            "monsoon": "Heavy monsoon rain accelerates pipe seepage and wall dampness",
        },
    },
    "Bathroom Fitting": {
        "cycle_days": 240,
        "tags": "bathroom sanitary commode shower mixer tap hot water geyser plumbing fitting upgrade",
        "seasons": {"pre_summer": 0.45, "monsoon": 0.55, "post_monsoon": 0.65, "winter": 0.85},
        "season_reason": {
            "winter": "Ideal time to check hot/cold shower mixers and bathroom water line seals",
        },
    },
    "Water Tank & Pump": {
        "cycle_days": 120,
        "tags": "water pump motor overhead tank plumbing pressure float valve clean water supply",
        "seasons": {"pre_summer": 0.80, "monsoon": 0.88, "post_monsoon": 0.60, "winter": 0.50},
        "season_reason": {
            "monsoon": "Monsoon waterlogging & sediment buildup strain water pumps and overhead tanks",
            "pre_summer": "Higher summer water consumption demands healthy motor pump operation",
        },
    },
    "Drain Cleaning": {
        "cycle_days": 90,
        "tags": "drain clog blockage kitchen sink bathroom pipe odor plumbing monsoon cleaning",
        "seasons": {"pre_summer": 0.55, "monsoon": 0.98, "post_monsoon": 0.65, "winter": 0.45},
        "season_reason": {
            "monsoon": "Monsoon drainage surge — preventive pipe & roof drain clearing avoids backflow",
        },
    },
    "Deep Home Cleaning": {
        "cycle_days": 60,
        "tags": "deep cleaning sanitization dust floor kitchen bathroom home hygiene allergy indoor air freshness",
        "seasons": {"pre_summer": 0.72, "monsoon": 0.65, "post_monsoon": 0.96, "winter": 0.80},
        "season_reason": {
            "post_monsoon": "Post-monsoon deep sanitization removes trapped humidity, mold & festive-season dust",
            "winter": "Dhaka dry-winter dust spike makes full-home deep cleaning high impact",
        },
    },
    "Sofa & Carpet": {
        "cycle_days": 120,
        "tags": "sofa upholstery carpet shampoo vacuum dust mites stains cleaning living room furniture",
        "seasons": {"pre_summer": 0.60, "monsoon": 0.55, "post_monsoon": 0.90, "winter": 0.82},
        "season_reason": {
            "post_monsoon": "Post-monsoon fabric shampooing removes damp odors and allergens",
        },
    },
    "Kitchen Cleaning": {
        "cycle_days": 75,
        "tags": "kitchen chimney exhaust grease cabinet degreasing hygiene cleaning pest prevention cooking",
        "seasons": {"pre_summer": 0.65, "monsoon": 0.75, "post_monsoon": 0.85, "winter": 0.75},
        "season_reason": {
            "post_monsoon": "Deep chimney & cabinet degreasing keeps kitchens pest-free and hygienic",
        },
    },
    "Water Tank Cleaning": {
        "cycle_days": 90,
        "tags": "water tank reserve underground overhead cleaning disinfection bacteria hygiene plumbing",
        "seasons": {"pre_summer": 0.85, "monsoon": 0.90, "post_monsoon": 0.70, "winter": 0.50},
        "season_reason": {
            "monsoon": "Waterborne contamination risk peaks in monsoon — disinfect overhead/reserve tanks",
            "pre_summer": "Pre-summer tank disinfection ensures clean water during peak usage",
        },
    },
    "Furniture Repair": {
        "cycle_days": 240,
        "tags": "carpentry wood furniture hinges wardrobe cabinet polish door repair living room",
        "seasons": {"pre_summer": 0.45, "monsoon": 0.65, "post_monsoon": 0.80, "winter": 0.70},
        "season_reason": {
            "post_monsoon": "Repair humidity-swollen wooden drawers, hinges & cabinets after monsoon",
        },
    },
    "Door & Window": {
        "cycle_days": 240,
        "tags": "carpentry door lock frame window hinge mosquito net alignment security wood",
        "seasons": {"pre_summer": 0.60, "monsoon": 0.70, "post_monsoon": 0.70, "winter": 0.78},
        "season_reason": {
            "winter": "Seal window frames and align doors to block winter dust and drafts",
        },
    },
    "Modular Kitchen": {
        "cycle_days": 365,
        "tags": "carpentry modular kitchen cabinet countertop storage renovation wood design",
        "seasons": {"pre_summer": 0.45, "monsoon": 0.35, "post_monsoon": 0.75, "winter": 0.80},
        "season_reason": {
            "winter": "Dry winter weather is ideal for modular kitchen woodwork and installations",
        },
    },
    "Interior Painting": {
        "cycle_days": 365,
        "tags": "painting interior wall damp putty emulsion color renovation home refresh",
        "seasons": {"pre_summer": 0.55, "monsoon": 0.30, "post_monsoon": 0.94, "winter": 0.90},
        "season_reason": {
            "post_monsoon": "Low humidity post-monsoon gives fastest paint curing and damp wall restoration",
            "winter": "Dry winter air provides optimal finish for interior wall painting",
        },
    },
    "Exterior Painting": {
        "cycle_days": 365,
        "tags": "painting exterior weathercoat facade wall protection rain sun building",
        "seasons": {"pre_summer": 0.65, "monsoon": 0.20, "post_monsoon": 0.85, "winter": 0.92},
        "season_reason": {
            "winter": "Rain-free winter months are the safest window for exterior weathercoat painting",
        },
    },
    "Waterproofing": {
        "cycle_days": 365,
        "tags": "waterproofing roof dampness wall leakage seepage paint coating monsoon protection",
        "seasons": {"pre_summer": 0.75, "monsoon": 1.00, "post_monsoon": 0.70, "winter": 0.50},
        "season_reason": {
            "monsoon": "Critical monsoon trigger — stop roof seepage and damp walls before heavy downpours",
            "pre_summer": "Apply roof waterproofing ahead of the upcoming rainy season",
        },
    },
    "Cockroach & Ant": {
        "cycle_days": 90,
        "tags": "pest control cockroach ant gel spray kitchen hygiene insects sanitation monsoon",
        "seasons": {"pre_summer": 0.75, "monsoon": 0.94, "post_monsoon": 0.75, "winter": 0.45},
        "season_reason": {
            "monsoon": "Warm, humid monsoon weather triggers cockroach & ant breeding in kitchens",
        },
    },
    "Termite Treatment": {
        "cycle_days": 180,
        "tags": "pest control termite wood furniture cabinet damp drilling anti-termite protection",
        "seasons": {"pre_summer": 0.60, "monsoon": 0.88, "post_monsoon": 0.75, "winter": 0.50},
        "season_reason": {
            "monsoon": "High wood moisture during monsoon accelerates silent termite infestations",
        },
    },
    "Rodent Control": {
        "cycle_days": 120,
        "tags": "pest control rodent rat mouse sanitation store room kitchen hygiene sealing",
        "seasons": {"pre_summer": 0.50, "monsoon": 0.82, "post_monsoon": 0.70, "winter": 0.65},
        "season_reason": {
            "monsoon": "Waterlogged streets push rodents indoors seeking dry shelter",
        },
    },
}

SEASON_LABELS = {
    "pre_summer": "Pre-Summer Prep (Feb–Apr)",
    "monsoon": "Monsoon & High-Humidity (May–Sep)",
    "post_monsoon": "Post-Monsoon Refresh (Oct–Nov)",
    "winter": "Dry Winter Maintenance (Dec–Jan)",
}

SEASON_REPRESENTATIVE_MONTH = {
    "pre_summer": 3,
    "monsoon": 7,
    "post_monsoon": 10,
    "winter": 12,
}


def resolve_season(month: int | None = None, season_override: str | None = None) -> tuple[str, int]:
    if season_override and season_override in SEASON_LABELS:
        return season_override, SEASON_REPRESENTATIVE_MONTH[season_override]
    m = month if (month and 1 <= month <= 12) else datetime.now(local_tz()).month
    if m in (2, 3, 4):
        return "pre_summer", m
    if m in (5, 6, 7, 8, 9):
        return "monsoon", m
    if m in (10, 11):
        return "post_monsoon", m
    return "winter", m


def _knowledge_for(cat: ServiceCategory) -> dict:
    if cat.name in SERVICE_KNOWLEDGE:
        return SERVICE_KNOWLEDGE[cat.name]
    return {
        "cycle_days": 180,
        "tags": f"{cat.name} {cat.parent.name if cat.parent else ''} home maintenance repair service",
        "seasons": {"pre_summer": 0.5, "monsoon": 0.5, "post_monsoon": 0.5, "winter": 0.5},
        "season_reason": {},
    }


def _frequency_score(days_since: int | None, cycle_days: int, count: int) -> float:
    """Ramps up smoothly as elapsed days since last booking approach or exceed the maintenance cycle."""
    if days_since is None:
        return 0.25  # never booked -> neutral baseline
    ratio = days_since / max(cycle_days, 30)
    if ratio < 0.25:
        return 0.08  # very recently serviced
    if ratio < 0.65:
        return round(0.15 + 0.35 * ((ratio - 0.25) / 0.40), 4)
    if ratio < 1.0:
        return round(0.50 + 0.35 * ((ratio - 0.65) / 0.35), 4)
    # Overdue (>= 100% of cycle), slight boost for repeat maintenance habits
    repeat_bonus = min(0.10, 0.03 * max(0, count - 1))
    return min(1.0, round(0.85 + 0.15 * min(1.0, (ratio - 1.0) / 0.5) + repeat_bonus, 4))


def _best_provider_for_category(
    db: Session,
    category_id: int,
    providers: list[ProviderProfile],
    customer_area: str | None,
) -> TopProviderSuggestion | None:
    related = set(related_category_ids(db, category_id))
    candidates = [p for p in providers if any(s.category_id in related for s in p.specialties)]
    if not candidates:
        return None

    def rank_key(p: ProviderProfile):
        matched = None
        dist = 99.0
        if customer_area:
            near = geo.nearest_area(customer_area, None, [a.area for a in p.service_areas])
            if near is not None:
                matched, dist = near
        same_area = 1 if dist == 0 else 0
        within_radius = 1 if dist <= 8.0 else 0
        return (
            -same_area,
            -within_radius,
            dist,
            -int(p.is_credential_verified),
            -float(p.avg_rating),
            -p.completed_jobs,
        )

    best = sorted(candidates, key=rank_key)[0]
    matched_area = None
    if customer_area:
        near = geo.nearest_area(customer_area, None, [a.area for a in best.service_areas])
        if near:
            matched_area = near[0]
    elif best.service_areas:
        matched_area = best.service_areas[0].area

    return TopProviderSuggestion(
        provider_id=best.id,
        full_name=best.user.full_name,
        headline=best.headline,
        avg_rating=best.avg_rating,
        rating_count=best.rating_count,
        base_hourly_rate=best.base_hourly_rate,
        is_credential_verified=best.is_credential_verified,
        matched_area=matched_area,
    )


def generate_recommendations(
    db: Session,
    *,
    customer: User | None = None,
    limit: int = 6,
    month: int | None = None,
    season_override: str | None = None,
) -> RecommendationsResponse:
    season, eval_month = resolve_season(month, season_override)
    now = utcnow()

    # Load all active leaf service categories (sub-services)
    all_cats = db.scalars(
        select(ServiceCategory)
        .where(ServiceCategory.is_active.is_(True))
        .options(selectinload(ServiceCategory.parent))
        .order_by(ServiceCategory.id)
    ).all()
    parent_ids = {c.parent_id for c in all_cats if c.parent_id is not None}
    leaf_cats = [c for c in all_cats if c.id not in parent_ids]
    if not leaf_cats:
        leaf_cats = list(all_cats)

    cat_ids = [c.id for c in leaf_cats]
    cat_index = {cid: idx for idx, cid in enumerate(cat_ids)}
    cat_by_id = {c.id: c for c in leaf_cats}
    n_cats = len(leaf_cats)

    # Load all bookings, reviews, engagement logs to construct User x Category matrix
    bookings = db.scalars(select(Booking).where(Booking.category_id.is_not(None))).all()
    reviews = db.scalars(select(Review)).all()
    logs = db.scalars(select(ServiceEngagementLog).where(ServiceEngagementLog.category_id.is_not(None))).all()
    providers = db.scalars(
        select(ProviderProfile)
        .join(User, User.id == ProviderProfile.user_id)
        .where(
            User.is_active.is_(True),
            ProviderProfile.is_accepting_jobs.is_(True),
            ProviderProfile.base_hourly_rate > 0,
        )
        .options(*profile_loader())
    ).all()

    review_by_booking = {r.booking_id: r.rating for r in reviews}

    # Build user-category interaction dictionary
    user_interactions: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    customer_history_dates: dict[int, list[datetime]] = defaultdict(list)

    for b in bookings:
        cid = b.category_id
        if cid not in cat_index:
            continue
        weight = {
            BookingStatus.COMPLETED: 4.0,
            BookingStatus.CONFIRMED: 3.0,
            BookingStatus.IN_PROGRESS: 3.0,
            BookingStatus.QUOTED: 2.2,
            BookingStatus.PENDING: 2.0,
            BookingStatus.DISPUTED: 1.0,
            BookingStatus.CANCELLED: 0.3,
        }.get(b.status, 1.0)
        if b.id in review_by_booking:
            weight += (review_by_booking[b.id] - 3.0) * 0.5  # positive reviews strengthen affinity
        user_interactions[b.customer_id][cid] += max(0.2, weight)
        if customer and b.customer_id == customer.id and b.status != BookingStatus.CANCELLED:
            customer_history_dates[cid].append(aware(b.completed_at or b.scheduled_start or b.created_at))

    log_weights = {
        "completed": 1.2,
        "reviewed": 1.0,
        "booked": 1.0,
        "match_request": 0.9,
        "profile_view": 0.5,
        "search": 0.6,
    }
    for lg in logs:
        if lg.category_id in cat_index:
            user_interactions[lg.customer_id][lg.category_id] += log_weights.get(lg.event_type, 0.4)

    # Ensure current customer is represented if logged in
    user_ids = sorted(user_interactions.keys())
    if customer and customer.id not in user_interactions:
        user_ids.append(customer.id)
    u_index = {uid: i for i, uid in enumerate(user_ids)}
    n_users = len(user_ids)

    # Construct User x Category matrix M (shape: n_users x n_cats)
    M = np.zeros((max(n_users, 1), n_cats), dtype=np.float64)
    for uid, cat_map in user_interactions.items():
        row = u_index[uid]
        for cid, val in cat_map.items():
            M[row, cat_index[cid]] = val

    # 1. Collaborative Filtering (User-User + Item-Item Cosine Similarity via Scikit-Learn)
    item_sim = cosine_similarity(M.T) if (n_users > 0 and np.any(M)) else np.zeros((n_cats, n_cats))
    np.fill_diagonal(item_sim, 0.0)

    has_personal_history = bool(customer and customer.id in user_interactions and sum(user_interactions[customer.id].values()) > 0)

    # Global popularity fallback (normalized 0..1)
    pop_raw = M.sum(axis=0)
    pop_norm = pop_raw / pop_raw.max() if pop_raw.max() > 0 else np.zeros(n_cats)

    cf_scores = np.zeros(n_cats, dtype=np.float64)
    if has_personal_history and n_users >= 2:
        target_row = u_index[customer.id]
        target_vec = M[target_row]
        # User-User cosine similarity
        user_sim = cosine_similarity(M[target_row : target_row + 1], M)[0]
        user_sim[target_row] = 0.0
        sim_sum = np.abs(user_sim).sum()
        uu_pred = (user_sim @ M) / sim_sum if sim_sum > 1e-9 else np.zeros(n_cats)

        # Item-Item cosine similarity projection (captures cross-service patterns)
        ii_denom = np.abs(item_sim).sum(axis=1) + 1e-9
        ii_pred = (item_sim @ target_vec) / ii_denom

        # Blend User-User (55%) + Item-Item (45%)
        uu_norm = uu_pred / uu_pred.max() if uu_pred.max() > 0 else np.zeros(n_cats)
        ii_norm = ii_pred / ii_pred.max() if ii_pred.max() > 0 else np.zeros(n_cats)
        cf_scores = 0.55 * uu_norm + 0.45 * ii_norm
    else:
        cf_scores = pop_norm.copy()

    # 2. Content-Based Filtering (Scikit-Learn TfidfVectorizer + Cosine Similarity)
    corpus = []
    for c in leaf_cats:
        k = _knowledge_for(c)
        parent_name = c.parent.name if c.parent else ""
        doc = f"{c.name} {parent_name} {c.description or ''} {k['tags']}"
        corpus.append(doc)

    cb_scores = np.zeros(n_cats, dtype=np.float64)
    try:
        tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        X_tfidf = tfidf.fit_transform(corpus)  # shape: n_cats x vocab
        if has_personal_history:
            target_weights = M[u_index[customer.id]]
            w_sum = target_weights.sum()
            if w_sum > 0:
                profile_vec = np.asarray((target_weights / w_sum) @ X_tfidf.toarray()).reshape(1, -1)
                cb_raw = cosine_similarity(profile_vec, X_tfidf)[0]
                cb_scores = cb_raw / cb_raw.max() if cb_raw.max() > 0 else cb_raw
        else:
            # Seasonal query vector for public/cold-start content relevance
            seasonal_query = {
                "pre_summer": "air conditioner cooling ac summer electrical ips generator water tank cleaning",
                "monsoon": "monsoon rain leak plumbing drain waterproofing pest cockroach water tank pump",
                "post_monsoon": "deep cleaning sanitization interior painting sofa carpet pest hygiene furniture",
                "winter": "winter geyser heater appliance bathroom exterior painting interior painting window",
            }[season]
            q_vec = tfidf.transform([seasonal_query])
            cb_raw = cosine_similarity(q_vec, X_tfidf)[0]
            cb_scores = cb_raw / cb_raw.max() if cb_raw.max() > 0 else cb_raw
    except Exception:
        cb_scores = np.full(n_cats, 0.4)

    # Customer default area for provider matching
    customer_area = None
    if customer:
        addr = db.scalar(
            select(Address)
            .where(Address.user_id == customer.id)
            .order_by(Address.is_default.desc(), Address.id)
        )
        if addr:
            customer_area = addr.area

    mode = (
        "personalized_hybrid"
        if has_personal_history
        else ("cold_start_hybrid" if customer else "seasonal_public")
    )
    weights = WEIGHTS_PERSONALIZED if has_personal_history else WEIGHTS_COLD_START

    # Extract top cross-service user patterns from Item-Item Cosine Similarity matrix
    cross_patterns: list[CrossServicePattern] = []
    seen_pairs: set[tuple[int, int]] = set()
    binary_M = (M > 0).astype(int)
    co_occur = binary_M.T @ binary_M

    # Prefer pairs anchored on services the customer actually booked (if personalized)
    customer_booked_indices = (
        {cat_index[cid] for cid in customer_history_dates.keys() if cid in cat_index}
        if has_personal_history
        else set()
    )
    pair_candidates = []
    for i in range(n_cats):
        for j in range(n_cats):
            if i == j:
                continue
            sim_val = float(item_sim[i, j])
            co_cnt = int(co_occur[i, j])
            if sim_val >= 0.25 and co_cnt >= 1:
                pair_key = (min(i, j), max(i, j))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)
                # Orient pair so customer's booked service is the source if applicable
                src_i, tgt_j = (i, j)
                if j in customer_booked_indices and i not in customer_booked_indices:
                    src_i, tgt_j = (j, i)
                priority_boost = 1 if src_i in customer_booked_indices else 0
                pair_candidates.append((priority_boost, sim_val, co_cnt, src_i, tgt_j))

    pair_candidates.sort(key=lambda x: (-x[0], -x[1], -x[2]))
    for _, sim_val, co_cnt, src_i, tgt_j in pair_candidates[:4]:
        src_cat = leaf_cats[src_i]
        tgt_cat = leaf_cats[tgt_j]
        pct = int(round(sim_val * 100))
        cross_patterns.append(
            CrossServicePattern(
                source_category_id=src_cat.id,
                source_category_name=src_cat.name,
                target_category_id=tgt_cat.id,
                target_category_name=tgt_cat.name,
                cosine_similarity=round(sim_val, 3),
                co_occurrence_households=co_cnt,
                insight=f"Households booking {src_cat.name} frequently pair it with {tgt_cat.name} ({pct}% cosine similarity across {co_cnt} household{'s' if co_cnt != 1 else ''})",
            )
        )

    # Score every candidate service category
    scored_items = []
    for idx, cat in enumerate(leaf_cats):
        k = _knowledge_for(cat)
        cycle_days = int(k["cycle_days"])
        dates = sorted(customer_history_dates.get(cat.id, []))
        last_dt = dates[-1] if dates else None
        days_since = max(0, (now - last_dt).days) if last_dt else None

        s_cf = float(np.clip(cf_scores[idx], 0.0, 1.0))
        s_cb = float(np.clip(cb_scores[idx], 0.0, 1.0))
        s_freq = _frequency_score(days_since, cycle_days, len(dates))
        s_seas = float(k["seasons"].get(season, 0.5))

        hybrid = round(
            100.0
            * (
                weights["collaborative"] * s_cf
                + weights["content_based"] * s_cb
                + weights["frequency"] * s_freq
                + weights["seasonal"] * s_seas
            ),
            1,
        )

        # Urgency badge & transparent human-readable reasons
        reasons: list[str] = []
        if days_since is not None and days_since >= cycle_days:
            urgency = "overdue"
            reasons.append(f"Maintenance overdue — last serviced {days_since} days ago (recommended every {cycle_days} days)")
        elif days_since is not None and days_since >= int(cycle_days * 0.70):
            urgency = "due_soon"
            reasons.append(f"Maintenance due soon — {days_since} days since your last visit ({cycle_days}-day cycle)")
        elif s_seas >= 0.85:
            urgency = "seasonal_pick"
        elif s_cf >= 0.55 and days_since is None:
            urgency = "cross_service"
        else:
            urgency = "proactive"

        # Seasonal explanation
        s_msg = k.get("season_reason", {}).get(season)
        if s_msg:
            reasons.append(s_msg)
        elif s_seas >= 0.75:
            reasons.append(f"High seasonal relevance during {SEASON_LABELS[season]}")

        # Collaborative / Cross-service explanation
        if has_personal_history and s_cf >= 0.40:
            # Find strongest co-occurring category from customer's history
            best_src = None
            best_sim = 0.0
            for src_i in customer_booked_indices:
                if src_i != idx and item_sim[idx, src_i] > best_sim:
                    best_sim = float(item_sim[idx, src_i])
                    best_src = leaf_cats[src_i].name
            if best_src and best_sim >= 0.25:
                reasons.append(f"Cross-service pattern: customers who booked {best_src} also book {cat.name} ({int(round(best_sim * 100))}% match)")
            else:
                reasons.append(f"Popular with similar Dhaka households (CF cosine score {int(round(s_cf * 100))}%)")
        elif not has_personal_history and pop_norm[idx] >= 0.45:
            reasons.append("High platform booking demand across Dhaka neighborhoods")

        # Content-based explanation
        if s_cb >= 0.45:
            reasons.append(f"Matches your household maintenance profile (TF-IDF content similarity {int(round(s_cb * 100))}%)")

        if not reasons:
            reasons.append(f"Recommended every {cycle_days} days for preventive home care")

        scored_items.append(
            (
                hybrid,
                s_freq,
                s_seas,
                cat,
                cycle_days,
                days_since,
                last_dt,
                urgency,
                HybridSignalBreakdown(
                    collaborative=round(s_cf, 3),
                    content_based=round(s_cb, 3),
                    frequency=round(s_freq, 3),
                    seasonal=round(s_seas, 3),
                ),
                reasons[:3],
            )
        )

    scored_items.sort(key=lambda x: (-x[0], -x[1], -x[2]))

    recommendations: list[RecommendationItem] = []
    for rank, item in enumerate(scored_items[:limit], start=1):
        hybrid, _, _, cat, cycle_days, days_since, last_dt, urgency, signals, reasons = item
        recommendations.append(
            RecommendationItem(
                rank=rank,
                category_id=cat.id,
                category_name=cat.name,
                parent_name=cat.parent.name if cat.parent else None,
                slug=cat.slug,
                hybrid_score=hybrid,
                urgency=urgency,
                signals=signals,
                reasons=reasons,
                recommended_cycle_days=cycle_days,
                days_since_last=days_since,
                last_booked_at=last_dt,
                top_provider=_best_provider_for_category(db, cat.id, list(providers), customer_area),
            )
        )

    return RecommendationsResponse(
        metadata=RecommenderMetadata(
            algorithm="Hybrid Collaborative (User/Item Cosine) + Content-Based (TF-IDF Cosine) + Cycle Frequency + Seasonal Trigger",
            mode=mode,
            active_season=season,
            active_season_label=SEASON_LABELS[season],
            evaluated_month=eval_month,
            customer_area=customer_area,
            users_in_matrix=n_users,
            categories_in_matrix=n_cats,
            weights=HybridSignalBreakdown(**weights),
        ),
        recommendations=recommendations,
        cross_service_patterns=cross_patterns,
    )
