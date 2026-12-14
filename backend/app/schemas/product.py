from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: Optional[str]
    icon_name: str
    sort_order: int
    is_active: bool


class ProductCreateRequest(BaseModel):
    farm_id: int
    category_id: int
    name: str = Field(min_length=2, max_length=180)
    variety: Optional[str] = Field(default=None, max_length=120)
    description: str = Field(min_length=10, max_length=4000)
    price_per_unit: Decimal = Field(gt=0)
    unit: str = Field(pattern="^(kg|quintal|tonne|crate|bunch|piece)$")
    available_quantity: Decimal = Field(ge=0)
    low_stock_threshold: Decimal = Field(default=Decimal("10.000"), ge=0)
    min_order_qty: Decimal = Field(default=Decimal("1.000"), gt=0)
    max_order_qty: Optional[Decimal] = Field(default=None, gt=0)
    harvest_date: Optional[date] = None
    available_from: Optional[date] = None
    delivery_available: bool = True
    pickup_available: bool = True
    is_bulk_available: bool = False
    bulk_min_qty: Optional[Decimal] = Field(default=None, gt=0)
    bulk_price_per_unit: Optional[Decimal] = Field(default=None, gt=0)
    certification_claimed: Optional[str] = Field(default=None, max_length=120)
    ai_grade: Optional[str] = Field(default=None, pattern="^(A|B|C)$")
    farmer_confirmed_grade: Optional[str] = Field(default=None, pattern="^(A|B|C)$")
    quality_assessment_id: Optional[int] = None
    submit_for_listing: bool = True
    image_urls: List[str] = Field(default_factory=list)


class ProductUpdateRequest(BaseModel):
    category_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    variety: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, min_length=10, max_length=4000)
    price_per_unit: Optional[Decimal] = Field(default=None, gt=0)
    unit: Optional[str] = Field(default=None, pattern="^(kg|quintal|tonne|crate|bunch|piece)$")
    available_quantity: Optional[Decimal] = Field(default=None, ge=0)
    low_stock_threshold: Optional[Decimal] = Field(default=None, ge=0)
    min_order_qty: Optional[Decimal] = Field(default=None, gt=0)
    max_order_qty: Optional[Decimal] = Field(default=None, gt=0)
    harvest_date: Optional[date] = None
    available_from: Optional[date] = None
    delivery_available: Optional[bool] = None
    pickup_available: Optional[bool] = None
    is_bulk_available: Optional[bool] = None
    bulk_min_qty: Optional[Decimal] = Field(default=None, gt=0)
    bulk_price_per_unit: Optional[Decimal] = Field(default=None, gt=0)
    certification_claimed: Optional[str] = Field(default=None, max_length=120)
    farmer_confirmed_grade: Optional[str] = Field(default=None, pattern="^(A|B|C)$")
    listing_status: Optional[str] = Field(default=None, pattern="^(draft|pending_moderation|active|inactive|sold_out)$")
    image_urls: Optional[List[str]] = None


class StockAdjustmentRequest(BaseModel):
    available_quantity: Decimal = Field(ge=0)
    low_stock_threshold: Optional[Decimal] = Field(default=None, ge=0)


class ProductImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    image_url: str
    alt_text: str
    is_primary: bool
    sort_order: int


class ProductOut(BaseModel):
    id: int
    farmer_id: int
    farmer_user_id: int
    farmer_name: str
    farmer_verified: bool
    farmer_rating_avg: Decimal
    farmer_rating_count: int
    farm_id: int
    farm_name: str
    category_id: int
    category_name: str
    name: str
    slug: str
    variety: Optional[str]
    description: str
    price_per_unit: Decimal
    unit: str
    min_order_qty: Decimal
    max_order_qty: Optional[Decimal]
    available_quantity: Decimal
    reserved_quantity: Decimal
    low_stock_threshold: Decimal
    harvest_date: Optional[date]
    available_from: Optional[date]
    location_label: str
    district: str
    state: str
    pincode: str
    delivery_available: bool
    pickup_available: bool
    delivery_fee: Decimal
    serviceable_pincodes: List[str]
    is_bulk_available: bool
    bulk_min_qty: Optional[Decimal]
    bulk_price_per_unit: Optional[Decimal]
    certification_claimed: Optional[str]
    certification_verified: bool
    ai_grade: Optional[str]
    farmer_confirmed_grade: Optional[str]
    effective_grade: Optional[str]
    listing_status: str
    moderation_notes: Optional[str]
    views_count: int
    order_count: int
    images: List[ProductImageOut]
    created_at: datetime
    updated_at: datetime
