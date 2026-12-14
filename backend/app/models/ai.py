from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, utcnow


class QualityAssessment(Base, TimestampMixin):
    __tablename__ = "quality_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    farmer_id: Mapped[int] = mapped_column(
        ForeignKey("farmer_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_type: Mapped[str] = mapped_column(String(80), nullable=False)
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    suggested_grade: Mapped[str] = mapped_column(String(4), nullable=False)  # A | B | C
    farmer_confirmed_grade: Mapped[Optional[str]] = mapped_column(String(4), nullable=True)
    visual_observations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    detected_defects: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    confidence_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 3), nullable=True)
    model_version: Mapped[str] = mapped_column(String(80), default="cropcart-cv-proto-v1", nullable=False)
    assessment_mode: Mapped[str] = mapped_column(
        String(48), default="prototype_cv_heuristic", nullable=False
    )  # prototype_cv_heuristic | trained_model
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PricingRecommendation(Base, TimestampMixin):
    __tablename__ = "pricing_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    farmer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("farmer_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    variety: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    grade: Mapped[str] = mapped_column(String(4), default="B", nullable=False)
    unit: Mapped[str] = mapped_column(String(24), default="kg", nullable=False)
    district: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    suggested_min_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    suggested_regular_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    suggested_premium_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    data_source: Mapped[str] = mapped_column(String(180), nullable=False)
    data_freshness: Mapped[str] = mapped_column(String(120), nullable=False)
    reliability_indicator: Mapped[str] = mapped_column(String(32), nullable=False)  # low | medium | high
    sample_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class DemandForecast(Base, TimestampMixin):
    __tablename__ = "demand_forecasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    crop_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    district: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    forecast_period: Mapped[str] = mapped_column(String(64), default="next_14_days", nullable=False)
    trend_direction: Mapped[str] = mapped_column(String(24), nullable=False)  # rising | stable | falling
    predicted_demand_index: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    historical_order_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shortage_risk: Mapped[str] = mapped_column(String(24), default="low", nullable=False)  # low | medium | high
    is_demo_estimate: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    methodology_note: Mapped[str] = mapped_column(Text, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
