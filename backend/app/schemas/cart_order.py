from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.security import normalize_indian_phone, validate_pincode


class CartItemAddRequest(BaseModel):
    product_id: int
    quantity: Decimal = Field(gt=0)
    fulfilment_preference: str = Field(default="delivery", pattern="^(delivery|pickup)$")


class CartItemUpdateRequest(BaseModel):
    quantity: Decimal = Field(gt=0)
    fulfilment_preference: Optional[str] = Field(default=None, pattern="^(delivery|pickup)$")


class ShippingAddressInput(BaseModel):
    recipient_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=10, max_length=20)
    address_line: str = Field(min_length=3, max_length=300)
    village_or_area: str = Field(default="", max_length=120)
    city: str = Field(min_length=1, max_length=120)
    district: str = Field(min_length=1, max_length=120)
    state: str = Field(min_length=1, max_length=120)
    pincode: str = Field(min_length=6, max_length=12)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return normalize_indian_phone(v)

    @field_validator("pincode")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return validate_pincode(v)


class CheckoutCreateRequest(BaseModel):
    shipping_address: ShippingAddressInput
    fulfilment_by_farmer: Dict[str, str] = Field(default_factory=dict)
    buyer_notes: Optional[str] = Field(default=None, max_length=1000)
    idempotency_key: Optional[str] = Field(default=None, max_length=120)


class DemoPaymentExecuteRequest(BaseModel):
    checkout_group_id: int
    outcome: str = Field(default="success", pattern="^(success|fail)$")
    method_label: str = Field(default="Demo UPI Simulator", max_length=64)
    idempotency_key: Optional[str] = Field(default=None, max_length=120)


class OrderStatusTransitionRequest(BaseModel):
    next_status: str = Field(
        pattern="^(accepted|rejected|processing|ready_for_pickup|out_for_delivery|delivered|completed|cancelled)$"
    )
    note: Optional[str] = Field(default=None, max_length=500)
    tracking_note: Optional[str] = Field(default=None, max_length=500)


class RefundRequestCreate(BaseModel):
    order_id: int
    amount: Optional[Decimal] = Field(default=None, gt=0)
    reason: str = Field(min_length=5, max_length=1000)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: Optional[int]
    product_name_snapshot: str
    variety_snapshot: Optional[str]
    unit_snapshot: str
    grade_snapshot: Optional[str]
    farmer_name_snapshot: str
    image_url_snapshot: Optional[str]
    quantity: Decimal
    unit_price_snapshot: Decimal
    line_total: Decimal


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    checkout_group_id: int
    buyer_id: int
    farmer_id: int
    farm_id: int
    fulfilment_method: str
    order_status: str
    payment_status: str
    subtotal: Decimal
    delivery_fee: Decimal
    platform_fee: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    commission_amount: Decimal
    farmer_net_amount: Decimal
    shipping_address_snapshot: dict
    buyer_notes: Optional[str]
    cancellation_reason: Optional[str]
    rejection_reason: Optional[str]
    status_history: list
    accepted_at: Optional[datetime]
    delivered_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    items: List[OrderItemOut] = Field(default_factory=list)
