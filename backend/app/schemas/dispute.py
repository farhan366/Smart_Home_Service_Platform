from datetime import datetime
from decimal import Decimal
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from app.models import DisputeCategory, DisputePriority, DisputeStatus

class DisputeCreate(BaseModel):
    booking_id: int
    category: DisputeCategory
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=160)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=15, max_length=3000)]
    disputed_amount: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    priority: DisputePriority = DisputePriority.MEDIUM


class DisputeCommentIn(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=2000)]


class DisputeStatusUpdate(BaseModel):
    status: DisputeStatus
    priority: DisputePriority | None = None
    resolution_note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)] | None = None
    refund_amount: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    message: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_resolution(self):
        terminal = (DisputeStatus.RESOLVED_REFUND, DisputeStatus.RESOLVED_REWORK, DisputeStatus.REJECTED)
        if self.status in terminal and not self.resolution_note:
            raise ValueError("Provide a resolution note when closing or resolving a dispute")
        if self.status == DisputeStatus.RESOLVED_REFUND and (self.refund_amount is None or self.refund_amount <= 0):
            raise ValueError("Specify a positive refund amount when resolving with a refund")
        return self


class DisputeEvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dispute_id: int
    uploader_role: str
    uploader_name: str | None = None
    original_filename: str
    mime_type: str
    file_size: int
    caption: str | None = None
    created_at: datetime


class DisputeEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_role: str
    actor_name: str | None = None
    from_status: str | None = None
    to_status: str
    message: str
    created_at: datetime


class DisputeRead(BaseModel):
    id: int
    ticket_code: str
    booking_id: int
    category: DisputeCategory
    status: DisputeStatus
    priority: DisputePriority
    subject: str
    description: str
    disputed_amount: Decimal | None = None
    customer_id: int
    customer_name: str
    provider_id: int
    provider_name: str
    provider_headline: str | None = None
    service_name: str | None = None
    service_area: str | None = None
    booking_amount: Decimal | None = None
    provider_response: str | None = None
    provider_responded_at: datetime | None = None
    resolution_note: str | None = None
    refund_amount: Decimal | None = None
    resolved_by_name: str | None = None
    resolved_at: datetime | None = None
    evidence_count: int = 0
    created_at: datetime
    updated_at: datetime


class DisputeDetail(DisputeRead):
    evidences: list[DisputeEvidenceRead] = []
    events: list[DisputeEventRead] = []
