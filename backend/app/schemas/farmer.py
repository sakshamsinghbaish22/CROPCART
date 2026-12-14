from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import validate_pincode


class FarmPayload(BaseModel):
    farm_name: str = Field(min_length=2, max_length=180)
    village: str = Field(min_length=1, max_length=120)
    district: str = Field(min_length=1, max_length=120)
    state: str = Field(min_length=1, max_length=120)
    pincode: str = Field(min_length=6, max_length=12)
    size_acres: Optional[Decimal] = Field(default=None, ge=0)
    irrigation_type: Optional[str] = Field(default=None, max_length=80)
    primary_crops: List[str] = Field(default_factory=list)
    description: Optional[str] = Field(default=None, max_length=2000)
    delivery_available: bool = True
    pickup_available: bool = True
    serviceable_pincodes: List[str] = Field(default_factory=list)
    delivery_radius_km: int = Field(default=35, ge=1, le=500)
    delivery_fee: Decimal = Field(default=Decimal("40.00"), ge=0)
    min_order_value: Decimal = Field(default=Decimal("100.00"), ge=0)
    prep_time_hours: int = Field(default=12, ge=1, le=168)

    @field_validator("pincode")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return validate_pincode(v)


class FarmerOnboardingRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: Optional[str] = None
    village: str = Field(min_length=1, max_length=120)
    district: str = Field(min_length=1, max_length=120)
    state: str = Field(min_length=1, max_length=120)
    pincode: str = Field(min_length=6, max_length=12)
    bio: Optional[str] = Field(default=None, max_length=1500)
    products_cultivated: List[str] = Field(default_factory=list)
    years_experience: Optional[int] = Field(default=None, ge=0, le=90)
    farm: FarmPayload

    @field_validator("pincode")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return validate_pincode(v)


class FarmOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    farmer_id: int
    farm_name: str
    village: str
    district: str
    state: str
    pincode: str
    size_acres: Optional[Decimal]
    irrigation_type: Optional[str]
    primary_crops: Optional[List[str]]
    description: Optional[str]
    photos: Optional[List[str]]
    delivery_available: bool
    pickup_available: bool
    serviceable_pincodes: Optional[List[str]]
    delivery_radius_km: int
    delivery_fee: Decimal
    min_order_value: Decimal
    prep_time_hours: int


class VerificationDocOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doc_type: str
    original_filename: str
    mime_type: str
    file_size: int
    status: str
    review_notes: Optional[str]
    created_at: datetime


class FarmerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    village: str
    district: str
    state: str
    pincode: str
    bio: Optional[str]
    products_cultivated: Optional[List[str]]
    years_experience: Optional[int]
    onboarding_completed: bool
    verification_status: str
    verification_notes: Optional[str]
    verified_at: Optional[datetime]
    rating_avg: Decimal
    rating_count: int
    completed_orders_count: int
    farms: List[FarmOut] = Field(default_factory=list)
    verification_documents: List[VerificationDocOut] = Field(default_factory=list)
