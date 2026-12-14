from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        Index(
            "uq_single_admin_role",
            "role",
            unique=True,
            sqlite_where=text("role = 'admin'"),
            postgresql_where=text("role = 'admin'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True, index=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # farmer | buyer | admin
    buyer_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # consumer | business
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    suspension_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    farmer_profile: Mapped[Optional["FarmerProfile"]] = relationship(
        back_populates="user", uselist=False, foreign_keys="FarmerProfile.user_id"
    )
    buyer_profile: Mapped[Optional["BuyerProfile"]] = relationship(
        back_populates="user", uselist=False
    )
    business_profile: Mapped[Optional["BusinessProfile"]] = relationship(
        back_populates="user", uselist=False
    )


class FarmerProfile(Base, TimestampMixin):
    __tablename__ = "farmer_profiles"
    __table_args__ = (
        Index("ix_farmer_profiles_location", "state", "district", "pincode"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    village: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    district: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    pincode: Mapped[str] = mapped_column(String(12), default="", nullable=False, index=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    products_cultivated: Mapped[Optional[list]] = mapped_column(JSON, default=list, nullable=True)
    years_experience: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="not_submitted", nullable=False, index=True
    )  # not_submitted | pending | verified | rejected | suspended
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0.00"), nullable=False)
    rating_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_orders_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped["User"] = relationship(back_populates="farmer_profile", foreign_keys=[user_id])
    farms: Mapped[List["Farm"]] = relationship(back_populates="farmer", cascade="all, delete-orphan")
    verification_documents: Mapped[List["VerificationDocument"]] = relationship(
        back_populates="farmer", cascade="all, delete-orphan"
    )


class BuyerProfile(Base, TimestampMixin):
    __tablename__ = "buyer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    default_address_line: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    village_or_area: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    city: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    district: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    state: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    pincode: Mapped[str] = mapped_column(String(12), default="", nullable=False, index=True)
    delivery_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship(back_populates="buyer_profile")


class BusinessProfile(Base, TimestampMixin):
    __tablename__ = "business_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    business_type: Mapped[str] = mapped_column(
        String(50), default="restaurant", nullable=False
    )  # restaurant | grocery_store | retailer | bulk_purchaser | institutional
    gstin_optional: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    contact_person: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    business_phone: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    business_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    delivery_address: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    city: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    district: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    state: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    pincode: Mapped[str] = mapped_column(String(12), default="", nullable=False, index=True)
    typical_monthly_volume: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    verified_business: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship(back_populates="business_profile")


class Farm(Base, TimestampMixin):
    __tablename__ = "farms"
    __table_args__ = (
        Index("ix_farms_location", "state", "district", "pincode"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_name: Mapped[str] = mapped_column(String(180), nullable=False)
    village: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    district: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    state: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    pincode: Mapped[str] = mapped_column(String(12), default="", nullable=False, index=True)
    latitude: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)
    size_acres: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)
    irrigation_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    primary_crops: Mapped[Optional[list]] = mapped_column(JSON, default=list, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    photos: Mapped[Optional[list]] = mapped_column(JSON, default=list, nullable=True)

    delivery_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    pickup_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    serviceable_pincodes: Mapped[Optional[list]] = mapped_column(JSON, default=list, nullable=True)
    delivery_radius_km: Mapped[int] = mapped_column(Integer, default=35, nullable=False)
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("40.00"), nullable=False)
    min_order_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("100.00"), nullable=False)
    prep_time_hours: Mapped[int] = mapped_column(Integer, default=12, nullable=False)

    farmer: Mapped["FarmerProfile"] = relationship(back_populates="farms")


class VerificationDocument(Base, TimestampMixin):
    __tablename__ = "verification_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # land_record | farmer_id_card | fpo_certificate | organic_certificate | farm_photo | other
    file_key: Mapped[str] = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )  # pending | approved | rejected | correction_requested
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    farmer: Mapped["FarmerProfile"] = relationship(back_populates="verification_documents")
