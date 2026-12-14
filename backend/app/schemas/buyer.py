from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import validate_pincode


class BuyerOnboardingRequest(BaseModel):
    buyer_type: str = Field(default="consumer", pattern="^(consumer|business)$")
    default_address_line: str = Field(min_length=3, max_length=300)
    village_or_area: str = Field(default="", max_length=120)
    city: str = Field(min_length=1, max_length=120)
    district: str = Field(min_length=1, max_length=120)
    state: str = Field(min_length=1, max_length=120)
    pincode: str = Field(min_length=6, max_length=12)
    delivery_instructions: Optional[str] = Field(default=None, max_length=500)

    # Business fields (required if buyer_type == "business")
    business_name: Optional[str] = Field(default=None, max_length=200)
    business_type: Optional[str] = Field(default="restaurant", max_length=50)
    gstin_optional: Optional[str] = Field(default=None, max_length=32)
    contact_person: Optional[str] = Field(default=None, max_length=150)
    business_phone: Optional[str] = Field(default=None, max_length=20)
    business_email: Optional[str] = Field(default=None, max_length=255)
    typical_monthly_volume: Optional[str] = Field(default=None, max_length=120)

    @field_validator("pincode")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return validate_pincode(v)


class BuyerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    default_address_line: str
    village_or_area: str
    city: str
    district: str
    state: str
    pincode: str
    delivery_instructions: Optional[str]
    onboarding_completed: bool


class BusinessProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    business_name: str
    business_type: str
    gstin_optional: Optional[str]
    contact_person: str
    business_phone: str
    business_email: Optional[str]
    delivery_address: str
    city: str
    district: str
    state: str
    pincode: str
    typical_monthly_volume: Optional[str]
    verified_business: bool


class QuoteRequestCreate(BaseModel):
    product_id: int
    requested_qty: Decimal = Field(gt=0)
    target_price: Optional[Decimal] = Field(default=None, gt=0)
    delivery_pincode: str = Field(min_length=6, max_length=12)
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("delivery_pincode")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return validate_pincode(v)


class QuoteRespondRequest(BaseModel):
    status: str = Field(pattern="^(quoted|declined|accepted)$")
    farmer_quoted_price: Optional[Decimal] = Field(default=None, gt=0)
    farmer_notes: Optional[str] = Field(default=None, max_length=1000)
