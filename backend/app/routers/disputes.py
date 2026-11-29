
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, require_admin, require_customer
from app.db.session import get_db
from app.models import (
    Dispute,
    DisputeCategory,
    DisputeEvidence,
    DisputePriority,
    DisputeStatus,
    ProviderProfile,
    User,
    UserRole,
)
from app.schemas.dispute import (
    DisputeCommentIn,
    DisputeCreate,
    DisputeDetail,
    DisputeEvidenceRead,
    DisputeRead,
    DisputeStatusUpdate,
)
from app.services import dispute_service as ds

router = APIRouter(prefix="/disputes", tags=["Disputes & Support"])


@router.post("", response_model=DisputeDetail, status_code=status.HTTP_201_CREATED)
def create_dispute(
    payload: DisputeCreate, user: User = Depends(require_customer), db: Session = Depends(get_db)
):
    return ds.open_dispute(db, user, payload)


@router.get("", response_model=list[DisputeRead])
def list_disputes(
    status_filter: DisputeStatus | None = Query(None, alias="status"),
    category: DisputeCategory | None = Query(None),
    priority: DisputePriority | None = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Dispute).options(*ds.dispute_loader())
    if user.role == UserRole.CUSTOMER:
        stmt = stmt.where(Dispute.customer_id == user.id)
    elif user.role == UserRole.PROVIDER:
        profile = db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == user.id))
        if profile is None:
            return []
        stmt = stmt.where(Dispute.provider_id == profile.id)

    if status_filter is not None:
        stmt = stmt.where(Dispute.status == status_filter)
    if category is not None:
        stmt = stmt.where(Dispute.category == category)
    if priority is not None:
        stmt = stmt.where(Dispute.priority == priority)

    rows = db.scalars(stmt.order_by(Dispute.created_at.desc()).limit(100)).all()
    return [ds.serialize_dispute(d) for d in rows]


@router.get("/{dispute_id}", response_model=DisputeDetail)
def get_dispute(
    dispute_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return ds.serialize_dispute(ds.get_authorized_dispute(db, user, dispute_id), detail=True)


@router.post("/{dispute_id}/evidence", response_model=DisputeEvidenceRead, status_code=status.HTTP_201_CREATED)
def upload_evidence(
    dispute_id: int,
    file: UploadFile = File(...),
    caption: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ds.save_dispute_evidence(db, user, dispute_id, file, caption)


@router.get("/{dispute_id}/evidence/{evidence_id}/file")
def download_evidence(
    dispute_id: int,
    evidence_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dispute = ds.get_authorized_dispute(db, user, dispute_id)
    ev = next((e for e in dispute.evidences if e.id == evidence_id), None)
    if ev is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evidence file not found")
    path = Path(ev.file_path)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evidence file is no longer available on disk")
    return FileResponse(path, media_type=ev.mime_type, filename=ev.original_filename)


@router.post("/{dispute_id}/comment", response_model=DisputeDetail)
def comment_dispute(
    dispute_id: int,
    payload: DisputeCommentIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ds.add_comment(db, user, dispute_id, payload.message)


@router.patch("/{dispute_id}/status", response_model=DisputeDetail)
def update_dispute_status(
    dispute_id: int,
    payload: DisputeStatusUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return ds.update_status(db, admin, dispute_id, payload)
