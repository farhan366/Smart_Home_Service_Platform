from __future__ import annotations

import enum
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM as PGEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


def pg_enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    """Persist enum *values* (lowercase) rather than member names."""
    return Enum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e])


def pg_enum_shared(enum_cls: type[enum.Enum], name: str) -> Enum:
    """Reference an enum type that another table already creates. create_type=False stops Alembic from
    emitting a second CREATE TYPE (which fails on PostgreSQL with 'type already exists')."""
    return PGEnum(enum_cls, name=name, values_callable=lambda e: [m.value for m in e], create_type=False)


# Enums
class UserRole(str, enum.Enum):
    CUSTOMER = "customer"
    PROVIDER = "provider"
    ADMIN = "admin"


class DocumentType(str, enum.Enum):
    NATIONAL_ID = "national_id"
    TRADE_LICENSE = "trade_license"
    TRAINING_CERTIFICATE = "training_certificate"
    OTHER = "other"


class VerificationStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class BookingStatus(str, enum.Enum):
    PENDING = "pending"
    QUOTED = "quoted"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    DISPUTED = "disputed"


class QuotationStatus(str, enum.Enum):
    SUBMITTED = "submitted"   # awaiting the customer's decision
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"   # superseded by a revised quotation, or the provider backed out
    EXPIRED = "expired"


class QuoteItemType(str, enum.Enum):
    LABOR = "labor"
    MATERIAL = "material"


# --- Module 3 Enums (Dispute Resolution) ---
class DisputeCategory(str, enum.Enum):
    WORKMANSHIP = "workmanship"
    BILLING = "billing"
    UNFULFILLED_SLOT = "unfulfilled_slot"
    BEHAVIOR = "behavior"
    OTHER = "other"


class DisputeStatus(str, enum.Enum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    AWAITING_INFO = "awaiting_info"
    RESOLVED_REFUND = "resolved_refund"
    RESOLVED_REWORK = "resolved_rework"
    REJECTED = "rejected"


class DisputePriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


ACTIVE_BOOKING_STATUSES = (
    BookingStatus.PENDING,
    BookingStatus.QUOTED,
    BookingStatus.CONFIRMED,
    BookingStatus.IN_PROGRESS,
)

OPEN_DISPUTE_STATUSES = (
    DisputeStatus.OPEN,
    DisputeStatus.UNDER_REVIEW,
    DisputeStatus.AWAITING_INFO,
)

RESOLVED_DISPUTE_STATUSES = (
    DisputeStatus.RESOLVED_REFUND,
    DisputeStatus.RESOLVED_REWORK,
    DisputeStatus.REJECTED,
)


# Identity
class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(20), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[UserRole] = mapped_column(pg_enum(UserRole, "user_role"), default=UserRole.CUSTOMER, index=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    addresses: Mapped[list[Address]] = relationship(
        back_populates="user", cascade="all, delete-orphan", order_by="Address.id"
    )
    provider_profile: Mapped[ProviderProfile | None] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    engagement_logs: Mapped[list[ServiceEngagementLog]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )


class Address(TimestampMixin, Base):
    __tablename__ = "addresses"
    __table_args__ = (
        # At most one default address per user, enforced by the database.
        Index(
            "uq_addresses_one_default_per_user",
            "user_id",
            unique=True,
            postgresql_where=text("is_default"),
            sqlite_where=text("is_default"),
        ),
        CheckConstraint("latitude IS NULL OR latitude BETWEEN -90 AND 90", name="ck_addresses_lat"),
        CheckConstraint("longitude IS NULL OR longitude BETWEEN -180 AND 180", name="ck_addresses_lng"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(60))  # "Home", "Office"
    area: Mapped[str] = mapped_column(String(80), index=True)  # Area / Thana
    city: Mapped[str] = mapped_column(String(80))
    street: Mapped[str] = mapped_column(String(255))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    user: Mapped[User] = relationship(back_populates="addresses")


# Service catalog
class ServiceCategory(TimestampMixin, Base):
    """Self-referencing tree: Electrical (root) -> AC Servicing (child)."""

    __tablename__ = "service_categories"
    __table_args__ = (UniqueConstraint("parent_id", "name", name="uq_category_parent_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("service_categories.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    icon: Mapped[str | None] = mapped_column(String(50))  # lucide icon name for the UI
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    parent: Mapped[ServiceCategory | None] = relationship(back_populates="children", remote_side="ServiceCategory.id")
    children: Mapped[list[ServiceCategory]] = relationship(
        back_populates="parent", cascade="all, delete-orphan", order_by="ServiceCategory.sort_order"
    )


# Provider profiling
class ProviderProfile(TimestampMixin, Base):
    __tablename__ = "provider_profiles"
    __table_args__ = (
        CheckConstraint("base_hourly_rate >= 0", name="ck_provider_hourly_rate"),
        CheckConstraint("min_fixed_rate >= 0", name="ck_provider_min_rate"),
        CheckConstraint("avg_rating BETWEEN 0 AND 5", name="ck_provider_avg_rating"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    headline: Mapped[str | None] = mapped_column(String(160))
    bio: Mapped[str | None] = mapped_column(Text)
    years_experience: Mapped[int] = mapped_column(SmallInteger, default=0, server_default=text("0"))
    base_hourly_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, index=True)
    min_fixed_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    is_accepting_jobs: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    # Verification badges
    is_contact_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    is_credential_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    # Denormalised aggregates; written by Module 3 (reviews) / Module 2 (completed jobs).
    avg_rating: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=0, server_default=text("0"), index=True)
    rating_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    completed_jobs: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))

    user: Mapped[User] = relationship(back_populates="provider_profile")
    specialties: Mapped[list[ProviderSpecialty]] = relationship(
        back_populates="provider", cascade="all, delete-orphan"
    )
    service_areas: Mapped[list[ProviderServiceArea]] = relationship(
        back_populates="provider", cascade="all, delete-orphan"
    )
    documents: Mapped[list[ProviderDocument]] = relationship(
        back_populates="provider", cascade="all, delete-orphan", order_by="ProviderDocument.id"
    )
    availability_rules: Mapped[list[AvailabilityRule]] = relationship(
        back_populates="provider", cascade="all, delete-orphan"
    )


class ProviderSpecialty(Base):
    __tablename__ = "provider_specialties"
    __table_args__ = (UniqueConstraint("provider_id", "category_id", name="uq_provider_category"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("service_categories.id", ondelete="CASCADE"), index=True)
    custom_hourly_rate: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))  # overrides base rate if set

    provider: Mapped[ProviderProfile] = relationship(back_populates="specialties")
    category: Mapped[ServiceCategory] = relationship()


class ProviderServiceArea(Base):
    __tablename__ = "provider_service_areas"
    __table_args__ = (UniqueConstraint("provider_id", "area", "city", name="uq_provider_area"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True)
    area: Mapped[str] = mapped_column(String(80), index=True)
    city: Mapped[str] = mapped_column(String(80))

    provider: Mapped[ProviderProfile] = relationship(back_populates="service_areas")


class ProviderDocument(TimestampMixin, Base):
    __tablename__ = "provider_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True)
    doc_type: Mapped[DocumentType] = mapped_column(pg_enum(DocumentType, "document_type"))
    title: Mapped[str] = mapped_column(String(120))
    file_path: Mapped[str] = mapped_column(String(500))  # private; never exposed via API
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(100))
    status: Mapped[VerificationStatus] = mapped_column(
        pg_enum(VerificationStatus, "verification_status"), default=VerificationStatus.PENDING, index=True
    )
    review_note: Mapped[str | None] = mapped_column(String(500))
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    provider: Mapped[ProviderProfile] = relationship(back_populates="documents")


# Operational calendar
class AvailabilityRule(TimestampMixin, Base):
    """Weekly recurring window. day_of_week: Monday=0 ... Sunday=6."""

    __tablename__ = "availability_rules"
    __table_args__ = (
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_rule_day"),
        CheckConstraint("end_time > start_time", name="ck_rule_time_order"),
        CheckConstraint("slot_minutes BETWEEN 15 AND 480", name="ck_rule_slot_minutes"),
        Index("ix_rule_provider_day", "provider_id", "day_of_week"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="CASCADE"))
    day_of_week: Mapped[int] = mapped_column(SmallInteger)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    slot_minutes: Mapped[int] = mapped_column(SmallInteger, default=60)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    provider: Mapped[ProviderProfile] = relationship(back_populates="availability_rules")


class Booking(TimestampMixin, Base):
    """Lifecycle: pending -> quoted -> confirmed -> in_progress -> completed (-> disputed -> completed/cancelled).
    Transitions are enforced in app.services.booking_service."""

    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("scheduled_end > scheduled_start", name="ck_booking_time_order"),
        CheckConstraint("complexity BETWEEN 1 AND 3", name="ck_booking_complexity"),
        Index("ix_booking_provider_window", "provider_id", "scheduled_start", "scheduled_end"),
        Index("ix_booking_provider_status", "provider_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="RESTRICT"))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("service_categories.id", ondelete="SET NULL"))
    address_id: Mapped[int | None] = mapped_column(ForeignKey("addresses.id", ondelete="SET NULL"))
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[BookingStatus] = mapped_column(
        pg_enum(BookingStatus, "booking_status"), default=BookingStatus.PENDING, index=True
    )
    notes: Mapped[str | None] = mapped_column(Text)  # the customer's task / problem description
    quoted_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))

    # --- Module 2 additions ---
    complexity: Mapped[int] = mapped_column(SmallInteger, default=2, server_default=text("2"))  # 1 simple .. 3 complex
    # Snapshot of the execution address so history survives edits/deletes of the saved address.
    service_area: Mapped[str | None] = mapped_column(String(80), index=True)
    address_text: Mapped[str | None] = mapped_column(String(500))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    cancelled_by: Mapped[str | None] = mapped_column(String(20))  # customer | provider | system
    cancel_reason: Mapped[str | None] = mapped_column(String(500))
    # Settlement, frozen at completion so later commission changes never rewrite history.
    final_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    platform_fee: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    net_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))

    customer: Mapped[User] = relationship(foreign_keys=[customer_id])
    provider: Mapped[ProviderProfile] = relationship(foreign_keys=[provider_id])
    category: Mapped[ServiceCategory | None] = relationship(foreign_keys=[category_id])
    quotations: Mapped[list[Quotation]] = relationship(
        back_populates="booking", cascade="all, delete-orphan", order_by="Quotation.version"
    )
    events: Mapped[list[BookingStatusEvent]] = relationship(
        back_populates="booking", cascade="all, delete-orphan", order_by="BookingStatusEvent.id"
    )
    review: Mapped[Review | None] = relationship(
        back_populates="booking", cascade="all, delete-orphan", uselist=False
    )
    disputes: Mapped[list[Dispute]] = relationship(
        back_populates="booking", cascade="all, delete-orphan", order_by="Dispute.id.desc()"
    )


class BookingStatusEvent(Base):
    """Append-only audit trail; drives the status timeline shown to both sides."""

    __tablename__ = "booking_status_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[BookingStatus | None] = mapped_column(pg_enum_shared(BookingStatus, "booking_status"))
    to_status: Mapped[BookingStatus] = mapped_column(pg_enum_shared(BookingStatus, "booking_status"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_role: Mapped[str] = mapped_column(String(20))  # customer | provider | admin | system
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    booking: Mapped[Booking] = relationship(back_populates="events")


class Quotation(TimestampMixin, Base):
    """An itemised labour + material estimate. A booking can have several versions (revisions);
    at most one is 'submitted' at a time."""

    __tablename__ = "quotations"
    __table_args__ = (
        UniqueConstraint("booking_id", "version", name="uq_quotation_booking_version"),
        CheckConstraint("total >= 0", name="ck_quotation_total"),
        Index(
            "uq_quotation_one_open_per_booking",
            "booking_id",
            unique=True,
            postgresql_where=text("status = 'submitted'"),
            sqlite_where=text("status = 'submitted'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="RESTRICT"), index=True)
    version: Mapped[int] = mapped_column(SmallInteger, default=1)
    status: Mapped[QuotationStatus] = mapped_column(
        pg_enum(QuotationStatus, "quotation_status"), default=QuotationStatus.SUBMITTED, index=True
    )
    labor_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    material_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    note: Mapped[str | None] = mapped_column(String(1000))
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(String(500))

    booking: Mapped[Booking] = relationship(back_populates="quotations")
    items: Mapped[list[QuotationItem]] = relationship(
        back_populates="quotation", cascade="all, delete-orphan", order_by="QuotationItem.id"
    )


class QuotationItem(Base):
    __tablename__ = "quotation_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_quote_item_qty"),
        CheckConstraint("unit_price >= 0", name="ck_quote_item_price"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    quotation_id: Mapped[int] = mapped_column(ForeignKey("quotations.id", ondelete="CASCADE"), index=True)
    item_type: Mapped[QuoteItemType] = mapped_column(pg_enum(QuoteItemType, "quote_item_type"))
    description: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    unit: Mapped[str] = mapped_column(String(20), default="pcs")
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    line_total: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    quotation: Mapped[Quotation] = relationship(back_populates="items")


class SlotLock(Base):
    __tablename__ = "slot_locks"
    __table_args__ = (Index("ix_lock_provider_window", "provider_id", "start_at", "end_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="CASCADE"))
    locked_by_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


# --- Module 3: Multi-Criteria Ratings & Reviews [Farhan] ---
class Review(TimestampMixin, Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),
        CheckConstraint("punctuality_rating BETWEEN 1 AND 5", name="ck_review_punctuality"),
        CheckConstraint("technical_skill_rating BETWEEN 1 AND 5", name="ck_review_technical"),
        CheckConstraint("professionalism_rating BETWEEN 1 AND 5", name="ck_review_professionalism"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True)
    rating: Mapped[int] = mapped_column(SmallInteger)  # Overall 1..5
    punctuality_rating: Mapped[int] = mapped_column(SmallInteger, default=5, server_default=text("5"))
    technical_skill_rating: Mapped[int] = mapped_column(SmallInteger, default=5, server_default=text("5"))
    professionalism_rating: Mapped[int] = mapped_column(SmallInteger, default=5, server_default=text("5"))
    comment: Mapped[str | None] = mapped_column(Text)
    provider_reply: Mapped[str | None] = mapped_column(Text)
    provider_replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    booking: Mapped[Booking] = relationship(back_populates="review")
    customer: Mapped[User] = relationship(foreign_keys=[customer_id])
    provider: Mapped[ProviderProfile] = relationship(foreign_keys=[provider_id])


# --- Module 3: Dispute Resolution & Media Evidence [Arafat] ---
class Dispute(TimestampMixin, Base):
    __tablename__ = "disputes"
    __table_args__ = (
        Index("ix_dispute_status_created", "status", "created_at"),
        CheckConstraint("disputed_amount IS NULL OR disputed_amount >= 0", name="ck_dispute_amount"),
        CheckConstraint("refund_amount IS NULL OR refund_amount >= 0", name="ck_dispute_refund"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_code: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True)
    category: Mapped[DisputeCategory] = mapped_column(pg_enum(DisputeCategory, "dispute_category"), index=True)
    status: Mapped[DisputeStatus] = mapped_column(
        pg_enum(DisputeStatus, "dispute_status"), default=DisputeStatus.OPEN, index=True
    )
    priority: Mapped[DisputePriority] = mapped_column(
        pg_enum(DisputePriority, "dispute_priority"), default=DisputePriority.MEDIUM
    )
    subject: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    disputed_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))

    provider_response: Mapped[str | None] = mapped_column(Text)
    provider_responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    resolution_note: Mapped[str | None] = mapped_column(Text)
    refund_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    resolved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    booking: Mapped[Booking] = relationship(back_populates="disputes")
    customer: Mapped[User] = relationship(foreign_keys=[customer_id])
    provider: Mapped[ProviderProfile] = relationship(foreign_keys=[provider_id])
    resolved_by: Mapped[User | None] = relationship(foreign_keys=[resolved_by_id])
    evidences: Mapped[list[DisputeEvidence]] = relationship(
        back_populates="dispute", cascade="all, delete-orphan", order_by="DisputeEvidence.id"
    )
    events: Mapped[list[DisputeEvent]] = relationship(
        back_populates="dispute", cascade="all, delete-orphan", order_by="DisputeEvent.id"
    )


class DisputeEvidence(TimestampMixin, Base):
    __tablename__ = "dispute_evidences"

    id: Mapped[int] = mapped_column(primary_key=True)
    dispute_id: Mapped[int] = mapped_column(ForeignKey("disputes.id", ondelete="CASCADE"), index=True)
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    uploader_role: Mapped[str] = mapped_column(String(20))  # customer | provider | admin
    file_path: Mapped[str] = mapped_column(String(500))     # private; served via authenticated endpoint
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(100))
    file_size: Mapped[int] = mapped_column(Integer, default=0)
    caption: Mapped[str | None] = mapped_column(String(255))

    dispute: Mapped[Dispute] = relationship(back_populates="evidences")
    uploaded_by: Mapped[User | None] = relationship(foreign_keys=[uploaded_by_id])


class DisputeEvent(Base):
    __tablename__ = "dispute_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    dispute_id: Mapped[int] = mapped_column(ForeignKey("disputes.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_role: Mapped[str] = mapped_column(String(20))  # customer | provider | admin | system
    actor_name: Mapped[str | None] = mapped_column(String(120))
    from_status: Mapped[str | None] = mapped_column(String(40))
    to_status: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    dispute: Mapped[Dispute] = relationship(back_populates="events")


class ServiceEngagementLog(Base):
    """Past service engagement / interaction events (training signal for Module 3's hybrid recommender)."""

    __tablename__ = "service_engagement_logs"
    __table_args__ = (Index("ix_engagement_customer_time", "customer_id", "occurred_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("provider_profiles.id", ondelete="SET NULL"))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("service_categories.id", ondelete="SET NULL"))
    booking_id: Mapped[int | None] = mapped_column(ForeignKey("bookings.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(40))  # profile_view | match_request | booked | completed | reviewed
    summary: Mapped[str | None] = mapped_column(String(255))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    customer: Mapped[User] = relationship(back_populates="engagement_logs")
