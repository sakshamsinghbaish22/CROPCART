from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import normalize_indian_phone, validate_pincode


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=10, max_length=20)
    email: Optional[EmailStr] = None
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(pattern="^(farmer|buyer)$")
    buyer_type: Optional[str] = Field(default="consumer", pattern="^(consumer|business)$")

    # Optional quick business name when registering as business buyer
    business_name: Optional[str] = Field(default=None, max_length=200)
    business_type: Optional[str] = Field(default="restaurant", max_length=50)
    pincode: Optional[str] = Field(default=None, max_length=12)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return normalize_indian_phone(v)

    @field_validator("pincode")
    @classmethod
    def check_pincode(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        return validate_pincode(v)


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=255)  # phone or email
    password: str = Field(min_length=1, max_length=128)


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    email: Optional[str]
    role: str
    buyer_type: Optional[str]
    avatar_url: Optional[str]
    preferred_language: str
    is_active: bool
    is_suspended: bool
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserSummary
    access_token: str
    csrf_token: str
    token_type: str = "bearer"
    onboarding_completed: bool = False
    verification_status: Optional[str] = None


class AccountSettingsUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    preferred_language: Optional[str] = Field(default=None, pattern="^(en|hi)$")


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)
