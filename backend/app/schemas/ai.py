from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class PricingRequest(BaseModel):
    crop_name: str = Field(min_length=2, max_length=120)
    variety: Optional[str] = Field(default=None, max_length=120)
    grade: str = Field(default="B", pattern="^(A|B|C)$")
    unit: str = Field(default="kg", pattern="^(kg|quintal|tonne|crate|bunch|piece)$")
    quantity: Decimal = Field(default=Decimal("50"), gt=0)
    district: Optional[str] = None
    state: Optional[str] = None
    product_id: Optional[int] = None


class GradeConfirmRequest(BaseModel):
    farmer_confirmed_grade: str = Field(pattern="^(A|B|C)$")


class AssistantQueryRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    pincode: Optional[str] = Field(default=None, max_length=12)


class FarmerMatchRequest(BaseModel):
    crop_query: Optional[str] = Field(default=None, max_length=120)
    pincode: Optional[str] = Field(default=None, max_length=12)
    preferred_grade: Optional[str] = Field(default=None, pattern="^(A|B|C)$")
    max_price: Optional[Decimal] = Field(default=None, gt=0)
    limit: int = Field(default=6, ge=1, le=20)
