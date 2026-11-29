from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.models import (
    OPEN_DISPUTE_STATUSES,
    RESOLVED_DISPUTE_STATUSES,
    Booking,
    BookingStatus,
    Dispute,
    DisputeCategory,
    DisputeEvent,
    DisputeEvidence,
    DisputePriority,
    DisputeStatus,
    ProviderProfile,
    User,
    UserRole,
)
from app.schemas.dispute import (
    DisputeCreate,
    DisputeDetail,
    DisputeEventRead,
    DisputeEvidenceRead,
    DisputeRead,
    DisputeStatusUpdate,
)
from app.services import booking_service as bs

MAX_EVIDENCE_FILES = 8
ALLOWED_EVIDENCE_UPLOADS = {
    "image/jpeg": (".jpg", b"\xff\xd8"),
    "image/png": (".png", b"\x89PNG"),
    "image/webp": (".webp", b"RIFF"),
    "application/pdf": (".pdf", b"%PDF"),
}

DISPUTABLE_BOOKING_STATUSES = (
    BookingStatus.CONFIRMED,
    BookingStatus.IN_PROGRESS,
    BookingStatus.COMPLETED,
)


def dispute_loader():
    return (
        selectinload(Dispute.customer),
        selectinload(Dispute.provider).selectinload(ProviderProfile.user),
        selectinload(Dispute.booking).selectinload(Booking.category),
        selectinload(Dispute.resolved_by),
        selectinload(Dispute.evidences).selectinload(DisputeEvidence.uploaded_by),
        selectinload(Dispute.events),
    )


def _next_ticket_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    count = db.scalar(select(func.count(Dispute.id))) or 0
    candidate = f"DSP-{year}-{count + 1:04d}"
    while db.scalar(select(Dispute.id).where(Dispute.ticket_code == candidate)):
        count += 1
        candidate = f"DSP-{year}-{count + 1:04d}"
    return candidate


def serialize_dispute(d: Dispute, *, detail: bool = False) -> DisputeRead | DisputeDetail:
    booking = d.booking
    cat = booking.category if booking else None
    booking_amount = (booking.final_amount or booking.quoted_amount) if booking else None
    base = {
        "id": d.id,
        "ticket_code": d.ticket_code,
        "booking_id": d.booking_id,
        "category": d.category,
        "status": d.status,
        "priority": d.priority,
        "subject": d.subject,
        "description": d.description,
        "disputed_amount": d.disputed_amount,
        "customer_id": d.customer_id,
        "customer_name": d.customer.full_name if d.customer else "Customer",
        "provider_id": d.provider_id,
        "provider_name": d.provider.user.full_name if (d.provider and d.provider.user) else "Technician",
        "provider_headline": d.provider.headline if d.provider else None,
        "service_name": cat.name if cat else "Home Service",
        "service_area": booking.service_area if booking else None,
        "booking_amount": booking_amount,
        "provider_response": d.provider_response,
        "provider_responded_at": d.provider_responded_at,
        "resolution_note": d.resolution_note,
        "refund_amount": d.refund_amount,
        "resolved_by_name": d.resolved_by.full_name if d.resolved_by else None,
        "resolved_at": d.resolved_at,
        "evidence_count": len(d.evidences or []),
        "created_at": d.created_at,
        "updated_at": d.updated_at,
    }
    if detail:
        base["evidences"] = [
            DisputeEvidenceRead(
                id=ev.id,
                dispute_id=ev.dispute_id,
                uploader_role=ev.uploader_role,
                uploader_name=ev.uploaded_by.full_name if ev.uploaded_by else ev.uploader_role.title(),
                original_filename=ev.original_filename,
                mime_type=ev.mime_type,
                file_size=ev.file_size,
                caption=ev.caption,
                created_at=ev.created_at,
            )
            for ev in (d.evidences or [])
        ]
        base["events"] = [DisputeEventRead.model_validate(e) for e in (d.events or [])]
        return DisputeDetail.model_validate(base)
    return DisputeRead.model_validate(base)


def get_authorized_dispute(db: Session, user: User, dispute_id: int) -> Dispute:
    dispute = db.scalar(select(Dispute).where(Dispute.id == dispute_id).options(*dispute_loader()))
    if dispute is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dispute ticket not found")
    if user.role == UserRole.ADMIN:
        return dispute
    if user.role == UserRole.CUSTOMER and dispute.customer_id == user.id:
        return dispute
    if user.role == UserRole.PROVIDER and dispute.provider and dispute.provider.user_id == user.id:
        return dispute
    raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have access to this dispute ticket")


def open_dispute(db: Session, customer: User, payload: DisputeCreate) -> DisputeDetail:
    booking = db.scalar(
        select(Booking)
        .where(Booking.id == payload.booking_id, Booking.customer_id == customer.id)
        .options(*bs.booking_loader())
    )
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Booking not found")
    if booking.status not in DISPUTABLE_BOOKING_STATUSES:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Cannot open a dispute on a {booking.status.value.replace('_', ' ')} booking",
        )
    existing_open = db.scalar(
        select(Dispute.id).where(
            Dispute.booking_id == booking.id,
            Dispute.status.in_(OPEN_DISPUTE_STATUSES),
        )
    )
    if existing_open is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "An open dispute ticket already exists for this booking")

    disputed_amt = payload.disputed_amount
    if disputed_amt is None:
        disputed_amt = booking.final_amount or booking.quoted_amount

    # Elevate priority automatically for billing or unfulfilled slot complaints if not explicitly set
    priority = payload.priority
    if payload.category == DisputeCategory.UNFULFILLED_SLOT and priority == DisputePriority.MEDIUM:
        priority = DisputePriority.HIGH

    ticket_code = _next_ticket_code(db)
    dispute = Dispute(
        ticket_code=ticket_code,
        booking_id=booking.id,
        customer_id=customer.id,
        provider_id=booking.provider_id,
        category=payload.category,
        status=DisputeStatus.OPEN,
        priority=priority,
        subject=payload.subject,
        description=payload.description,
        disputed_amount=disputed_amt,
    )
    db.add(dispute)
    db.flush()

    db.add(
        DisputeEvent(
            dispute_id=dispute.id,
            actor_id=customer.id,
            actor_role="customer",
            actor_name=customer.full_name,
            from_status=None,
            to_status=DisputeStatus.OPEN.value,
            message=f"Ticket {ticket_code} opened ({payload.category.value.replace('_', ' ')}): {payload.subject}",
        )
    )

    if booking.status != BookingStatus.DISPUTED:
        bs.transition(
            db,
            booking,
            BookingStatus.DISPUTED,
            actor_role="customer",
            actor_id=customer.id,
            note=f"Dispute {ticket_code} opened: {payload.subject}",
        )

    db.commit()
    loaded = db.scalar(select(Dispute).where(Dispute.id == dispute.id).options(*dispute_loader()))
    return serialize_dispute(loaded, detail=True)


def save_dispute_evidence(
    db: Session, user: User, dispute_id: int, file: UploadFile, caption: str | None
) -> DisputeEvidenceRead:
    dispute = get_authorized_dispute(db, user, dispute_id)
    if dispute.status in RESOLVED_DISPUTE_STATUSES and user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cannot upload evidence to a closed dispute ticket")
    if len(dispute.evidences) >= MAX_EVIDENCE_FILES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Maximum {MAX_EVIDENCE_FILES} evidence files allowed per ticket")

    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_EVIDENCE_UPLOADS:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Only JPG, PNG, WEBP images or PDF files are allowed as evidence",
        )
    ext, signature = ALLOWED_EVIDENCE_UPLOADS[mime]
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    content = file.file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File exceeds {settings.MAX_UPLOAD_MB} MB")
    if not content.startswith(signature):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File contents do not match declared file type")
    if mime == "image/webp" and content[8:12] != b"WEBP":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid WEBP image file")

    folder = Path(settings.UPLOAD_DIR) / "disputes" / str(dispute.id)
    folder.mkdir(parents=True, exist_ok=True)
    saved_path = folder / f"{uuid.uuid4().hex}{ext}"
    saved_path.write_bytes(content)

    orig_name = Path(file.filename or f"evidence{ext}").name[:255]
    ev = DisputeEvidence(
        dispute_id=dispute.id,
        uploaded_by_id=user.id,
        uploader_role=user.role.value,
        file_path=str(saved_path),
        original_filename=orig_name,
        mime_type=mime,
        file_size=len(content),
        caption=caption.strip()[:255] if caption and caption.strip() else None,
    )
    db.add(ev)
    db.add(
        DisputeEvent(
            dispute_id=dispute.id,
            actor_id=user.id,
            actor_role=user.role.value,
            actor_name=user.full_name,
            from_status=dispute.status.value,
            to_status=dispute.status.value,
            message=f"Uploaded evidence: {orig_name}" + (f" — {ev.caption}" if ev.caption else ""),
        )
    )
    db.commit()
    db.refresh(ev)
    return DisputeEvidenceRead(
        id=ev.id,
        dispute_id=ev.dispute_id,
        uploader_role=ev.uploader_role,
        uploader_name=user.full_name,
        original_filename=ev.original_filename,
        mime_type=ev.mime_type,
        file_size=ev.file_size,
        caption=ev.caption,
        created_at=ev.created_at,
    )


def add_comment(db: Session, user: User, dispute_id: int, message: str) -> DisputeDetail:
    dispute = get_authorized_dispute(db, user, dispute_id)
    if dispute.status in RESOLVED_DISPUTE_STATUSES and user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_409_CONFLICT, "This dispute ticket is already resolved")

    if user.role == UserRole.PROVIDER:
        dispute.provider_response = message
        dispute.provider_responded_at = datetime.now(timezone.utc)

    db.add(
        DisputeEvent(
            dispute_id=dispute.id,
            actor_id=user.id,
            actor_role=user.role.value,
            actor_name=user.full_name,
            from_status=dispute.status.value,
            to_status=dispute.status.value,
            message=message,
        )
    )
    db.commit()
    db.expire_all()
    return serialize_dispute(get_authorized_dispute(db, user, dispute_id), detail=True)


def update_status(db: Session, admin: User, dispute_id: int, payload: DisputeStatusUpdate) -> DisputeDetail:
    dispute = get_authorized_dispute(db, admin, dispute_id)
    prev = dispute.status
    dispute.status = payload.status
    if payload.priority is not None:
        dispute.priority = payload.priority
    if payload.resolution_note is not None:
        dispute.resolution_note = payload.resolution_note
    if payload.refund_amount is not None:
        dispute.refund_amount = payload.refund_amount

    now = datetime.now(timezone.utc)
    if payload.status in RESOLVED_DISPUTE_STATUSES:
        dispute.resolved_by_id = admin.id
        dispute.resolved_at = now
        booking = dispute.booking
        if booking and booking.status == BookingStatus.DISPUTED:
            target = (
                BookingStatus.CANCELLED
                if (
                    dispute.category == DisputeCategory.UNFULFILLED_SLOT
                    and payload.status == DisputeStatus.RESOLVED_REFUND
                )
                else BookingStatus.COMPLETED
            )
            bs.transition(
                db,
                booking,
                target,
                actor_role="admin",
                actor_id=admin.id,
                note=f"Dispute {dispute.ticket_code} resolved ({payload.status.value.replace('_', ' ')}): {payload.resolution_note}",
            )

    note_msg = payload.message or payload.resolution_note or f"Status updated to {payload.status.value.replace('_', ' ')}"
    if payload.status == DisputeStatus.RESOLVED_REFUND and payload.refund_amount:
        note_msg = f"Resolved with ৳{payload.refund_amount} refund — {note_msg}"

    db.add(
        DisputeEvent(
            dispute_id=dispute.id,
            actor_id=admin.id,
            actor_role="admin",
            actor_name=admin.full_name,
            from_status=prev.value,
            to_status=payload.status.value,
            message=note_msg,
        )
    )
    db.commit()
    db.expire_all()
    return serialize_dispute(get_authorized_dispute(db, admin, dispute_id), detail=True)
