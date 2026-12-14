from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ai import PricingRecommendation
from app.models.catalog import Product
from app.models.commerce import OrderItem

# Baseline reference ranges in INR/kg ONLY used as transparent fallback when DB sample_count < 2
SEED_BASELINE_PRICES_INR_PER_KG = {
    "tomato": Decimal("34.00"),
    "potato": Decimal("28.00"),
    "onion": Decimal("36.00"),
    "apple": Decimal("135.00"),
    "banana": Decimal("46.00"),
    "mango": Decimal("115.00"),
    "rice": Decimal("62.00"),
    "wheat": Decimal("32.00"),
    "turmeric": Decimal("165.00"),
    "chilli": Decimal("140.00"),
    "moong": Decimal("112.00"),
    "toor": Decimal("138.00"),
}

UNIT_TO_KG_APPROX = {
    "kg": Decimal("1"),
    "quintal": Decimal("100"),
    "tonne": Decimal("1000"),
}


def _round_money(val: Decimal) -> Decimal:
    return Decimal(val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class PricingOutput:
    crop_name: str
    grade: str
    unit: str
    suggested_min_price: Decimal
    suggested_regular_price: Decimal
    suggested_premium_price: Decimal
    reasoning: str
    data_source: str
    data_freshness: str
    reliability_indicator: str
    sample_count: int


def compute_smart_pricing(
    db: Session,
    *,
    crop_name: str,
    variety: Optional[str] = None,
    grade: str = "B",
    unit: str = "kg",
    quantity: Decimal = Decimal("50"),
    district: Optional[str] = None,
    state: Optional[str] = None,
    farmer_id: Optional[int] = None,
    product_id: Optional[int] = None,
    persist: bool = True,
) -> PricingOutput:
    term = crop_name.strip().lower()
    # Query active/historical listings with matching unit so incomparable units are never mixed
    matching_products = db.scalars(
        select(Product).where(
            func.lower(Product.name).contains(term),
            Product.unit == unit,
            Product.listing_status.in_(["active", "sold_out"]),
        )
    ).all()

    matching_orders = db.scalars(
        select(OrderItem).where(
            func.lower(OrderItem.product_name_snapshot).contains(term),
            OrderItem.unit_snapshot == unit,
        )
    ).all()

    prices: list[Decimal] = [Decimal(p.price_per_unit) for p in matching_products]
    prices.extend(Decimal(oi.unit_price_snapshot) for oi in matching_orders)

    regional_prices = [
        Decimal(p.price_per_unit)
        for p in matching_products
        if state and p.state.strip().lower() == state.strip().lower()
    ]

    sample_count = len(prices)
    used_baseline_fallback = False

    if sample_count >= 2:
        base_median = Decimal(str(median([float(x) for x in (regional_prices if len(regional_prices) >= 2 else prices)])))
        data_source = (
            f"CropCart platform listings & order history ({sample_count} comparable '{unit}' records"
            + (f", {len(regional_prices)} in {state}" if regional_prices else "")
            + ")."
        )
        data_freshness = "Live database snapshot (no external mandi API connected)."
    else:
        used_baseline_fallback = True
        kg_ref = Decimal("50.00")
        for key, ref_val in SEED_BASELINE_PRICES_INR_PER_KG.items():
            if key in term:
                kg_ref = ref_val
                break
        multiplier = UNIT_TO_KG_APPROX.get(unit, Decimal("1"))
        if sample_count == 1:
            base_median = (prices[0] + kg_ref * multiplier) / Decimal("2")
        else:
            base_median = kg_ref * multiplier
        data_source = (
            "Estimated baseline reference blended with sparse platform data "
            "(live Agmarknet/mandi price feeds are not connected)."
        )
        data_freshness = "Development baseline estimate."

    # Grade & bulk-quantity calibration
    grade_factor = {"A": Decimal("1.12"), "B": Decimal("1.00"), "C": Decimal("0.84")}.get(grade, Decimal("1.00"))
    qty_discount_factor = Decimal("0.95") if Decimal(quantity) >= Decimal("200") and unit == "kg" else Decimal("1.00")

    regular = _round_money(base_median * grade_factor * qty_discount_factor)
    min_price = _round_money(regular * Decimal("0.88"))
    premium = _round_money(regular * Decimal("1.14"))

    if sample_count >= 8:
        reliability = "high"
    elif sample_count >= 3:
        reliability = "medium"
    else:
        reliability = "low"

    reasoning_parts = [
        f"Calibrated for Grade {grade} {crop_name.strip()} per {unit}",
        f"using {sample_count} comparable platform price record(s)." if not used_baseline_fallback else "using CropCart baseline estimates due to low matching sample count.",
    ]
    if regional_prices:
        reasoning_parts.append(f"Weighted toward {len(regional_prices)} regional listing(s) in {state}.")
    if qty_discount_factor < Decimal("1.00"):
        reasoning_parts.append("Applied 5% high-volume competitiveness adjustment.")
    reasoning_parts.append("You always retain full control over your final selling price.")

    out = PricingOutput(
        crop_name=crop_name.strip(),
        grade=grade,
        unit=unit,
        suggested_min_price=min_price,
        suggested_regular_price=regular,
        suggested_premium_price=premium,
        reasoning=" ".join(reasoning_parts),
        data_source=data_source,
        data_freshness=data_freshness,
        reliability_indicator=reliability,
        sample_count=sample_count,
    )

    if persist:
        db.add(
            PricingRecommendation(
                product_id=product_id,
                farmer_id=farmer_id,
                crop_name=out.crop_name,
                variety=variety,
                grade=grade,
                unit=unit,
                district=district,
                state=state,
                suggested_min_price=out.suggested_min_price,
                suggested_regular_price=out.suggested_regular_price,
                suggested_premium_price=out.suggested_premium_price,
                reasoning=out.reasoning,
                data_source=out.data_source,
                data_freshness=out.data_freshness,
                reliability_indicator=out.reliability_indicator,
                sample_count=sample_count,
            )
        )
        db.flush()

    return out
