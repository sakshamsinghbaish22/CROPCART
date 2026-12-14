from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class ReviewCreateRequest(BaseModel):
    order_id: int
    product_id: int
    rating: int = Field(ge=1, le=5)
    title: Optional[str] = Field(default=None, max_length=160)
    comment: Optional[str] = Field(default=None, max_length=2000)


class ReviewReportRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class ConversationStartRequest(BaseModel):
    farmer_user_id: Optional[int] = None
    farmer_id: Optional[int] = None
    product_id: Optional[int] = None
    order_id: Optional[int] = None
    subject: str = Field(default="Product Enquiry", min_length=2, max_length=200)
    initial_message: str = Field(min_length=1, max_length=2000)


class MessageSendRequest(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class SupportTicketCreateRequest(BaseModel):
    category: str = Field(min_length=2, max_length=64)
    order_id: Optional[int] = None
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=3000)


class DisputeCreateRequest(BaseModel):
    order_id: int
    reason: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=10, max_length=3000)


class NotificationPreferenceUpdate(BaseModel):
    order_updates: Optional[bool] = None
    messages: Optional[bool] = None
    verification_and_account: Optional[bool] = None
    ai_and_demand: Optional[bool] = None
    email_enabled: Optional[bool] = None
    sms_enabled: Optional[bool] = None
    push_enabled: Optional[bool] = None
