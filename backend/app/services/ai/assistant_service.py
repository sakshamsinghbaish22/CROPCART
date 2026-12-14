from abc import ABC, abstractmethod
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.catalog import Category, Product
from app.models.commerce import Order
from app.models.user import FarmerProfile, User
from app.services.ai.demand_service import generate_demand_insights
from app.services.ai.matching_service import recommend_farmers_for_buyer
from app.services.ai.pricing_service import compute_smart_pricing

settings = get_settings()


class LLMProvider(ABC):
    @abstractmethod
    def synthesize(self, *, user_query: str, grounded_facts: str) -> str: ...


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def synthesize(self, *, user_query: str, grounded_facts: str) -> str:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.api_key)
            resp = client.chat.completions.create(
                model=self.model,
                temperature=0.2,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are CropCart Assistant for an Indian agricultural marketplace. "
                            "Answer ONLY using the verified database facts provided. Never invent prices, orders, "
                            "inventory, or farmer details. Keep INR formatted as ₹ and stay concise."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"User query: {user_query}\n\nVerified database facts:\n{grounded_facts}",
                    },
                ],
            )
            return resp.choices[0].message.content or grounded_facts
        except Exception:
            return grounded_facts


def _extract_known_crop(q: str) -> Optional[str]:
    for crop in ["tomato", "potato", "onion", "apple", "banana", "mango", "rice", "wheat", "turmeric", "chilli", "moong", "toor", "spinach", "okra"]:
        if crop in q:
            return crop
    return None


def answer_assistant_query(
    db: Session,
    *,
    user: Optional[User],
    query: str,
    pincode: Optional[str] = None,
) -> dict:
    q = query.strip().lower()
    role = user.role if user else "guest"
    cards: List[dict] = []
    grounded_lines: List[str] = []

    if role == "farmer" and user:
        farmer = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == user.id))
        if not farmer:
            return {
                "mode": "database_rule_fallback",
                "answer": "Please complete your farmer profile onboarding first so I can access your farm inventory and orders.",
                "cards": [],
            }

        if any(k in q for k in ["price", "rate", "sell", "cost", "pricing"]):
            crop = _extract_known_crop(q) or "tomato"
            pricing = compute_smart_pricing(
                db,
                crop_name=crop,
                grade="B",
                unit="kg",
                district=farmer.district,
                state=farmer.state,
                farmer_id=farmer.id,
                persist=False,
            )
            grounded_lines.append(
                f"Smart pricing estimate for Grade B {pricing.crop_name} ({pricing.unit}): "
                f"Min ₹{pricing.suggested_min_price}, Regular ₹{pricing.suggested_regular_price}, "
                f"Premium ₹{pricing.suggested_premium_price}. Source: {pricing.data_source}"
            )
            cards.append({"type": "pricing", "data": {
                "crop": pricing.crop_name,
                "unit": pricing.unit,
                "min": float(pricing.suggested_min_price),
                "regular": float(pricing.suggested_regular_price),
                "premium": float(pricing.suggested_premium_price),
                "reliability": pricing.reliability_indicator,
            }})

        elif any(k in q for k in ["demand", "trending", "popular", "shortage"]):
            demand = generate_demand_insights(db, farmer_id=farmer.id)
            top = demand["top_demand_crops"][:4]
            summary = ", ".join(f"{t['crop_name']} ({t['trend_direction']}, {t['historical_orders']} orders)" for t in top)
            grounded_lines.append(
                f"{demand['sufficiency_notice']} Top crops right now: {summary or 'No active demand records yet.'}"
            )
            cards.append({"type": "demand", "data": top})

        elif any(k in q for k in ["pending", "order", "orders"]):
            pending = db.scalars(
                select(Order).where(
                    Order.farmer_id == farmer.id,
                    Order.order_status.in_(["pending_acceptance", "accepted", "processing"]),
                )
            ).all()
            if not pending:
                grounded_lines.append("You currently have 0 pending or active orders.")
            else:
                lines = [f"{o.order_number}: ₹{o.total_amount} ({o.order_status.replace('_', ' ')})" for o in pending[:5]]
                grounded_lines.append(f"You have {len(pending)} active/pending order(s): " + "; ".join(lines))
                cards.append({"type": "orders", "data": [{"order_number": o.order_number, "status": o.order_status, "total": float(o.total_amount)} for o in pending[:5]]})

        elif any(k in q for k in ["earning", "earnings", "revenue", "income", "payout"]):
            completed = db.scalars(
                select(Order).where(
                    Order.farmer_id == farmer.id,
                    Order.order_status.in_(["delivered", "completed"]),
                )
            ).all()
            net_total = sum((Decimal(o.farmer_net_amount) for o in completed), Decimal("0.00"))
            all_paid = db.scalars(
                select(Order).where(Order.farmer_id == farmer.id, Order.payment_status == "paid")
            ).all()
            paid_total = sum((Decimal(o.farmer_net_amount) for o in all_paid), Decimal("0.00"))
            grounded_lines.append(
                f"From {len(completed)} delivered/completed order(s), your net farmer earnings total ₹{net_total:.2f}. "
                f"Across all paid orders ({len(all_paid)}), net value is ₹{paid_total:.2f}."
            )

        else:
            # Default / stock lookup
            prods = db.scalars(
                select(Product).options(joinedload(Product.inventory)).where(Product.farmer_id == farmer.id)
            ).all()
            if not prods:
                grounded_lines.append("You have no products listed yet. Use 'Add Product' to create your first listing.")
            else:
                stock_summary = ", ".join(
                    f"{p.name}: {p.inventory.available_quantity if p.inventory else 0} {p.unit} ({p.listing_status})"
                    for p in prods[:8]
                )
                grounded_lines.append(f"Your current farm inventory ({len(prods)} product(s)): {stock_summary}.")
                cards.append({
                    "type": "stock",
                    "data": [
                        {
                            "id": p.id,
                            "name": p.name,
                            "available": float(p.inventory.available_quantity) if p.inventory else 0,
                            "unit": p.unit,
                            "status": p.listing_status,
                        }
                        for p in prods[:8]
                    ],
                })

    else:
        # Buyer or Guest assistant (strictly public active marketplace data)
        crop = _extract_known_crop(q)
        grade_filter = "A" if "grade a" in q else ("B" if "grade b" in q else None)

        if any(k in q for k in ["compare", "cheapest", "lowest", "price"]):
            stmt = (
                select(Product)
                .options(joinedload(Product.inventory), joinedload(Product.farmer).joinedload(FarmerProfile.user))
                .where(Product.listing_status == "active")
            )
            if crop:
                stmt = stmt.where(func.lower(Product.name).contains(crop))
            matched = db.scalars(stmt).all()
            matched = [p for p in matched if p.inventory and p.inventory.available_quantity > 0]
            matched.sort(key=lambda p: (p.unit, Decimal(p.price_per_unit)))

            if not matched:
                grounded_lines.append(f"No active listings found matching '{crop or query}'.")
            else:
                # Group comparison strictly by unit so kg vs quintal are never conflated
                by_unit = {}
                for p in matched:
                    by_unit.setdefault(p.unit, []).append(p)
                parts = []
                for u, items in by_unit.items():
                    items_str = "; ".join(
                        f"{p.name} ({p.farmer.user.full_name if p.farmer and p.farmer.user else 'Farmer'}, {p.district}) — ₹{p.price_per_unit}/{u}"
                        for p in items[:4]
                    )
                    parts.append(f"Per {u}: {items_str}")
                grounded_lines.append("Unit-accurate price comparison: " + " | ".join(parts))
                cards.append({
                    "type": "products",
                    "data": [
                        {
                            "id": p.id,
                            "name": p.name,
                            "price": float(p.price_per_unit),
                            "unit": p.unit,
                            "grade": p.farmer_confirmed_grade or p.ai_grade,
                            "district": p.district,
                            "farmer_name": p.farmer.user.full_name if p.farmer and p.farmer.user else "Farmer",
                        }
                        for p in matched[:6]
                    ],
                })

        elif any(k in q for k in ["deliver", "pincode", "pin ", "nearby", "near", "match", "recommend", "grade"]):
            match_res = recommend_farmers_for_buyer(
                db,
                crop_query=crop,
                buyer_pincode=pincode,
                preferred_grade=grade_filter,
                limit=5,
            )
            recs = match_res["recommendations"]
            if not recs:
                grounded_lines.append("No matching active farmers found for those exact criteria right now.")
            else:
                desc = "; ".join(
                    f"{r['product_name']} by {r['farmer_name']} ({r['district']}) ₹{r['price_per_unit']}/{r['unit']} [{', '.join(r['reasons'][:2])}]"
                    for r in recs[:4]
                )
                grounded_lines.append(f"Top matched CropCart listings: {desc}.")
                cards.append({"type": "matches", "data": recs})

        elif any(k in q for k in ["where", "origin", "from", "farm", "source"]):
            stmt = (
                select(Product)
                .options(joinedload(Product.farm), joinedload(Product.farmer).joinedload(FarmerProfile.user))
                .where(Product.listing_status == "active")
            )
            if crop:
                stmt = stmt.where(func.lower(Product.name).contains(crop))
            prods = db.scalars(stmt.limit(5)).all()
            if prods:
                origins = "; ".join(
                    f"{p.name} comes from {p.farm.farm_name if p.farm else 'Farm'} in {p.location_label or p.district}, {p.state} (PIN {p.pincode})"
                    for p in prods
                )
                grounded_lines.append(f"Verified product origins: {origins}.")
            else:
                grounded_lines.append("I could not find an active listing matching that product origin query.")

        else:
            # General produce / category lookup
            stmt = (
                select(Product)
                .options(joinedload(Product.inventory), joinedload(Product.category), joinedload(Product.farmer).joinedload(FarmerProfile.user))
                .where(Product.listing_status == "active")
            )
            if crop:
                stmt = stmt.where(func.lower(Product.name).contains(crop))
            elif "vegetable" in q:
                cat = db.scalar(select(Category).where(Category.slug == "vegetables"))
                if cat:
                    stmt = stmt.where(Product.category_id == cat.id)
            elif "fruit" in q:
                cat = db.scalar(select(Category).where(Category.slug == "fruits"))
                if cat:
                    stmt = stmt.where(Product.category_id == cat.id)
            elif "spice" in q:
                cat = db.scalar(select(Category).where(Category.slug == "spices"))
                if cat:
                    stmt = stmt.where(Product.category_id == cat.id)
            elif "grain" in q:
                cat = db.scalar(select(Category).where(Category.slug == "grains"))
                if cat:
                    stmt = stmt.where(Product.category_id == cat.id)

            prods = db.scalars(stmt.limit(6)).all()
            if not prods:
                grounded_lines.append("No matching active produce found in the CropCart catalog right now.")
            else:
                summary = ", ".join(f"{p.name} (₹{p.price_per_unit}/{p.unit}, {p.district})" for p in prods)
                grounded_lines.append(f"Available fresh listings on CropCart: {summary}.")
                cards.append({
                    "type": "products",
                    "data": [
                        {
                            "id": p.id,
                            "name": p.name,
                            "price": float(p.price_per_unit),
                            "unit": p.unit,
                            "grade": p.farmer_confirmed_grade or p.ai_grade,
                            "district": p.district,
                            "farmer_name": p.farmer.user.full_name if p.farmer and p.farmer.user else "Farmer",
                        }
                        for p in prods
                    ],
                })

    raw_facts = "\n".join(grounded_lines)
    if settings.OPENAI_API_KEY:
        provider = OpenAIProvider(settings.OPENAI_API_KEY, settings.OPENAI_MODEL)
        answer = provider.synthesize(user_query=query, grounded_facts=raw_facts)
        mode = "openai_grounded_assistant"
    else:
        answer = raw_facts
        mode = "database_rule_fallback"

    return {
        "mode": mode,
        "answer": answer,
        "cards": cards,
    }
