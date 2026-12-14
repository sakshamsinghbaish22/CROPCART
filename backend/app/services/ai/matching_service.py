from decimal import Decimal
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.catalog import Product
from app.models.user import FarmerProfile


def recommend_farmers_for_buyer(
    db: Session,
    *,
    crop_query: Optional[str] = None,
    buyer_pincode: Optional[str] = None,
    preferred_grade: Optional[str] = None,
    max_price: Optional[Decimal] = None,
    limit: int = 6,
) -> dict:
    """Rank active farmers using explainable proximity, grade, price, verification, and rating criteria."""
    products = db.scalars(
        select(Product)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
            joinedload(Product.images),
        )
        .where(Product.listing_status == "active")
    ).unique().all()

    term = crop_query.strip().lower() if crop_query else None
    pin = buyer_pincode.strip() if buyer_pincode else None

    candidates: List[dict] = []
    for p in products:
        if not p.inventory or Decimal(p.inventory.available_quantity) <= 0:
            continue
        if term and term not in p.name.lower() and not (p.variety and term in p.variety.lower()):
            continue
        effective_grade = p.farmer_confirmed_grade or p.ai_grade
        if preferred_grade and effective_grade != preferred_grade:
            continue
        if max_price is not None and Decimal(p.price_per_unit) > max_price:
            continue

        score = 0.0
        reasons: List[str] = []

        # 1. Proximity & serviceability
        serviceable_pins = [str(x) for x in (p.farm.serviceable_pincodes or [])] if p.farm else []
        if pin:
            if p.pincode == pin or pin in serviceable_pins:
                score += 35
                reasons.append(f"Directly services PIN {pin}")
            elif p.pincode[:3] == pin[:3]:
                score += 24
                reasons.append(f"Nearby postal zone ({p.district}, {p.state})")
            else:
                score += 8
                reasons.append(f"Ships/pickup from {p.district}, {p.state}")
        else:
            score += 15
            reasons.append(f"Located in {p.district}, {p.state}")

        # 2. Verification status (strictly honest)
        if p.farmer and p.farmer.verification_status == "verified":
            score += 18
            reasons.append("Verified CropCart farmer")
        else:
            reasons.append("Verification pending/unverified")

        # 3. Quality Grade
        if effective_grade == "A":
            score += 14
            reasons.append("Grade A visual quality")
        elif effective_grade == "B":
            score += 9
            reasons.append("Grade B visual quality")

        # 4. Genuine completed-order ratings
        if p.farmer and p.farmer.rating_count > 0 and Decimal(p.farmer.rating_avg) > 0:
            rating_val = float(p.farmer.rating_avg)
            score += min(15.0, rating_val * 3.0)
            reasons.append(
                f"{rating_val:.1f}★ from {p.farmer.rating_count} verified review(s)"
            )
        elif p.farmer and p.farmer.completed_orders_count > 0:
            score += 5
            reasons.append(f"{p.farmer.completed_orders_count} completed order(s)")

        # 5. Stock & fulfilment availability
        if p.delivery_available and p.pickup_available:
            score += 8
            reasons.append("Supports both delivery & farm pickup")
        elif p.delivery_available:
            score += 5
            reasons.append("Supports farmer-managed delivery")

        primary_img = next((img.image_url for img in p.images if img.is_primary), None)
        if not primary_img and p.images:
            primary_img = p.images[0].image_url

        candidates.append(
            {
                "product_id": p.id,
                "product_name": p.name,
                "variety": p.variety,
                "price_per_unit": float(p.price_per_unit),
                "unit": p.unit,
                "effective_grade": effective_grade,
                "available_quantity": float(p.inventory.available_quantity),
                "farmer_id": p.farmer_id,
                "farmer_name": p.farmer.user.full_name if p.farmer and p.farmer.user else "Farmer",
                "farm_name": p.farm.farm_name if p.farm else "",
                "farmer_verified": bool(p.farmer and p.farmer.verification_status == "verified"),
                "rating_avg": float(p.farmer.rating_avg) if p.farmer else 0.0,
                "rating_count": p.farmer.rating_count if p.farmer else 0,
                "district": p.district,
                "state": p.state,
                "pincode": p.pincode,
                "image_url": primary_img,
                "match_score": round(score, 1),
                "reasons": reasons,
            }
        )

    candidates.sort(key=lambda c: (-c["match_score"], c["price_per_unit"]))
    return {
        "methodology": "Weighted explainable ranking across PIN proximity, verification status, quality grade, genuine purchase ratings, and fulfilment support.",
        "recommendations": candidates[:limit],
    }
