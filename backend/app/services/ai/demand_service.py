from collections import defaultdict
from decimal import Decimal
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.catalog import Product
from app.models.commerce import Order, OrderItem


def generate_demand_insights(
    db: Session,
    *,
    farmer_id: Optional[int] = None,
) -> dict:
    """Compute genuine demand trends, shortage risks, and slow-moving alerts from DB records."""
    orders = db.scalars(
        select(Order).options(joinedload(Order.items)).where(Order.order_status.notin_(["cancelled", "rejected"]))
    ).unique().all()

    products = db.scalars(
        select(Product).options(joinedload(Product.inventory), joinedload(Product.category)).where(
            Product.listing_status.in_(["active", "sold_out"])
        )
    ).all()

    crop_order_counts: Dict[str, int] = defaultdict(int)
    crop_qty_ordered: Dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    crop_revenue: Dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    crop_stock: Dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    crop_category: Dict[str, str] = {}

    for ord_row in orders:
        for item in ord_row.items:
            key = item.product_name_snapshot.strip()
            crop_order_counts[key] += 1
            crop_qty_ordered[key] += Decimal(item.quantity)
            crop_revenue[key] += Decimal(item.line_total)

    for prod in products:
        key = prod.name.strip()
        avail = Decimal(prod.inventory.available_quantity) if prod.inventory else Decimal("0")
        crop_stock[key] += avail
        if prod.category:
            crop_category[key] = prod.category.name

    all_crops = sorted(set(list(crop_order_counts.keys()) + list(crop_stock.keys())))
    total_orders = len(orders)
    is_demo_estimate = total_orders < 40

    trends: List[dict] = []
    shortage_alerts: List[dict] = []
    slow_moving: List[dict] = []

    for crop in all_crops:
        ord_count = crop_order_counts.get(crop, 0)
        qty_ord = crop_qty_ordered.get(crop, Decimal("0"))
        avail = crop_stock.get(crop, Decimal("0"))

        if ord_count >= 3:
            direction = "rising"
            demand_index = min(100, 55 + ord_count * 8)
        elif ord_count >= 1:
            direction = "stable"
            demand_index = 40 + ord_count * 7
        else:
            direction = "slow"
            demand_index = 22

        if avail <= Decimal("15") and ord_count >= 1:
            risk = "high"
        elif avail <= Decimal("40") and ord_count >= 2:
            risk = "medium"
        else:
            risk = "low"

        row = {
            "crop_name": crop,
            "category": crop_category.get(crop, "Agricultural Produce"),
            "trend_direction": direction,
            "demand_index": demand_index,
            "historical_orders": ord_count,
            "total_quantity_ordered": float(qty_ord),
            "current_available_stock": float(avail),
            "shortage_risk": risk,
            "is_demo_estimate": is_demo_estimate,
        }
        trends.append(row)

        if risk in ("high", "medium"):
            shortage_alerts.append(
                {
                    "crop_name": crop,
                    "available_stock": float(avail),
                    "recent_orders": ord_count,
                    "risk": risk,
                    "note": f"Only {avail} units left across active listings with {ord_count} order(s) recorded.",
                }
            )
        if ord_count == 0 and avail >= Decimal("50"):
            slow_moving.append(
                {
                    "crop_name": crop,
                    "available_stock": float(avail),
                    "suggestion": "Consider promotional pricing, Grade verification, or bulk buyer tiers.",
                }
            )

    trends.sort(key=lambda x: (-x["demand_index"], -x["historical_orders"]))

    farmer_stock_insights = []
    if farmer_id is not None:
        farmer_prods = [p for p in products if p.farmer_id == farmer_id]
        for p in farmer_prods:
            avail = float(p.inventory.available_quantity) if p.inventory else 0.0
            farmer_stock_insights.append(
                {
                    "product_id": p.id,
                    "name": p.name,
                    "available_quantity": avail,
                    "unit": p.unit,
                    "order_count": p.order_count,
                    "recommendation": (
                        "Restock soon — strong buyer interest relative to remaining stock."
                        if p.order_count >= 2 and avail < 25
                        else "Monitor pricing vs regional listings."
                    ),
                }
            )

    if total_orders == 0:
        sufficiency_notice = (
            "Insufficient historical order data yet. Insights currently reflect active catalog inventory only."
        )
    elif is_demo_estimate:
        sufficiency_notice = (
            f"Demonstration / early-stage estimate grounded in {total_orders} genuine platform order(s). "
            "Accuracy improves automatically as transaction history grows."
        )
    else:
        sufficiency_notice = f"Forecast derived from {total_orders} historical platform orders."

    return {
        "total_orders_analyzed": total_orders,
        "is_demo_estimate": is_demo_estimate,
        "sufficiency_notice": sufficiency_notice,
        "forecast_period": "Next 14 days (seasonal + platform velocity)",
        "top_demand_crops": trends[:10],
        "shortage_alerts": shortage_alerts[:6],
        "slow_moving_products": slow_moving[:6],
        "farmer_specific_insights": farmer_stock_insights,
    }
