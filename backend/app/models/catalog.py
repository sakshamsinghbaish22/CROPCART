from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Category(Base, TimestampMixin):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon_name: Mapped[str] = mapped_column(String(64), default="Sprout", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_discovery", "listing_status", "category_id", "district", "state"),
        Index("ix_products_farmer", "farmer_id", "listing_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True)

    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(220), nullable=False, index=True)
    variety: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    price_per_unit: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(24), default="kg", nullable=False)  # kg | quintal | tonne | crate | bunch | piece
    min_order_qty: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("1.000"), nullable=False)
    max_order_qty: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 3), nullable=True)

    harvest_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    available_from: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    location_label: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    district: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(120), default="", nullable=False, index=True)
    pincode: Mapped[str] = mapped_column(String(12), default="", nullable=False, index=True)

    delivery_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    pickup_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    is_bulk_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bulk_min_qty: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 3), nullable=True)
    bulk_price_per_unit: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)

    certification_claimed: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    certification_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    ai_grade: Mapped[Optional[str]] = mapped_column(String(4), nullable=True)  # A | B | C
    farmer_confirmed_grade: Mapped[Optional[str]] = mapped_column(String(4), nullable=True)

    listing_status: Mapped[str] = mapped_column(
        String(32), default="pending_moderation", nullable=False, index=True
    )  # draft | pending_moderation | active | rejected | inactive | sold_out
    moderation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    views_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    order_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    category: Mapped["Category"] = relationship()
    farmer: Mapped["FarmerProfile"] = relationship()
    farm: Mapped["Farm"] = relationship()
    images: Mapped[List["ProductImage"]] = relationship(
        back_populates="product", cascade="all, delete-orphan", order_by="ProductImage.sort_order"
    )
    inventory: Mapped[Optional["ProductInventory"]] = relationship(
        back_populates="product", uselist=False, cascade="all, delete-orphan"
    )


class ProductImage(Base, TimestampMixin):
    __tablename__ = "product_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    alt_text: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    product: Mapped["Product"] = relationship(back_populates="images")


class ProductInventory(Base, TimestampMixin):
    __tablename__ = "product_inventory"
    __table_args__ = (
        CheckConstraint("available_quantity >= 0", name="ck_inventory_available_non_neg"),
        CheckConstraint("reserved_quantity >= 0", name="ck_inventory_reserved_non_neg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    available_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    reserved_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    total_sold_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("0.000"), nullable=False)
    low_stock_threshold: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("10.000"), nullable=False)

    product: Mapped["Product"] = relationship(back_populates="inventory")


class InventoryReservation(Base, TimestampMixin):
    __tablename__ = "inventory_reservations"
    __table_args__ = (
        Index("ix_reservations_expiry", "status", "expires_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    checkout_group_id: Mapped[int] = mapped_column(
        ForeignKey("checkout_groups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="active", nullable=False
    )  # active | converted | released | expired
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
