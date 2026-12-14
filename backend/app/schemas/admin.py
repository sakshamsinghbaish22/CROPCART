from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class VerificationReviewRequest(BaseModel):
    decision: str = Field(pattern="^(verified|rejected|correction_requested|suspended|restored)$")
    notes: str = Field(min_length=2, max_length=1500)


class ProductModerationRequest(BaseModel):
    decision: str = Field(pattern="^(active|rejected|inactive)$")
    notes: Optional[str] = Field(default=None, max_length=1000)
    certification_verified: Optional[bool] = None


class UserSuspensionRequest(BaseModel):
    suspend: bool
    reason: Optional[str] = Field(default=None, max_length=1000)


class CategoryCreateUpdateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)
    icon_name: str = Field(default="Sprout", max_length=64)
    sort_order: int = Field(default=0, ge=0, le=500)
    is_active: bool = True


class CommissionConfigUpdate(BaseModel):
    percentage: Decimal = Field(ge=0, le=50)
    fixed_fee: Decimal = Field(ge=0, le=1000)


class TaxConfigUpdate(BaseModel):
    enabled: bool
    rate_pct: Decimal = Field(ge=0, le=30)
    label: str = Field(default="Configured Tax", max_length=64)


class DeliveryConfigUpdate(BaseModel):
    default_radius_km: int = Field(ge=1, le=500)
    max_delivery_fee: Decimal = Field(ge=0, le=5000)
    reservation_ttl_minutes: int = Field(ge=5, le=120)


class RefundResolutionRequest(BaseModel):
    status: str = Field(pattern="^(approved|processed|rejected)$")
    notes: Optional[str] = Field(default=None, max_length=1000)


class DisputeResolutionRequest(BaseModel):
    status: str = Field(pattern="^(under_review|resolved_refund|resolved_no_refund|closed)$")
    refund_eligible: bool = False
    recommended_refund_amount: Optional[Decimal] = Field(default=None, ge=0)
    admin_notes: str = Field(min_length=3, max_length=2000)
    execute_demo_refund: bool = False


class SupportTicketUpdateRequest(BaseModel):
    status: str = Field(pattern="^(open|in_progress|waiting_for_user|resolved|closed)$")
    admin_response: Optional[str] = Field(default=None, max_length=2000)
    resolution_notes: Optional[str] = Field(default=None, max_length=2000)
