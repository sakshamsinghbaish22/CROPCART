import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.catalog import Product
from app.models.commerce import Cart, CartItem, CheckoutGroup, Order, OrderItem
from app.models.finance import CommissionRecord, DeliveryRecord
from app.models.system import PlatformSetting
from app.models.user import Farm, FarmerProfile, User
from app.services.inventory import release_expired_reservations, reserve_stock_atomic
from app.services.logistics import check_farm_serviceability
from app.services.notifications import NotificationService

TWO_PLACES = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def get_financial_settings(db: Session) -> tuple[Decimal, Decimal, Decimal]:
    """Read commission %, fixed fee, and tax % from platform_settings (all 0 in dev unless set)."""
    commission_pct = Decimal("0.00")
    fixed_fee = Decimal("0.00")
    tax_pct = Decimal("0.00")

    comm_row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == "commission_config"))
    if comm_row and isinstance(comm_row.value_json, dict):
        commission_pct = Decimal(str(comm_row.value_json.get("percentage", 0)))
        fixed_fee = Decimal(str(comm_row.value_json.get("fixed_fee", 0)))

    tax_row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == "tax_config"))
    if tax_row and isinstance(tax_row.value_json, dict) and tax_row.value_json.get("enabled"):
        tax_pct = Decimal(str(tax_row.value_json.get("rate_pct", 0)))

    return commission_pct, fixed_fee, tax_pct


def resolve_effective_unit_price(product: Product, quantity: Decimal) -> Decimal:
    if (
        product.is_bulk_available
        and product.bulk_min_qty is not None
        and product.bulk_price_per_unit is not None
        and Decimal(quantity) >= Decimal(product.bulk_min_qty)
    ):
        return money(Decimal(product.bulk_price_per_unit))
    return money(Decimal(product.price_per_unit))


def execute_multi_farmer_checkout(
    db: Session,
    *,
    buyer: User,
    shipping_address: dict,
    fulfilment_by_farmer: Optional[Dict[str, str]] = None,
    buyer_notes: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    clear_cart: bool = True,
    explicit_items: Optional[List[dict]] = None,
) -> CheckoutGroup:
    if idempotency_key:
        existing = db.scalar(
            select(CheckoutGroup).where(
                CheckoutGroup.idempotency_key == idempotency_key,
                CheckoutGroup.buyer_id == buyer.id,
            )
        )
        if existing:
            return existing

    # Always clean up expired unpaid reservations before checking stock
    release_expired_reservations(db)

    line_requests: List[tuple[Product, Decimal, str]] = []
    if explicit_items is not None:
        if not explicit_items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Checkout items cannot be empty.")
        for entry in explicit_items:
            product = db.scalar(
                select(Product)
                .options(joinedload(Product.inventory), joinedload(Product.images), joinedload(Product.farm), joinedload(Product.farmer).joinedload(FarmerProfile.user))
                .where(Product.id == entry["product_id"])
            )
            if not product:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product #{entry['product_id']} not found.")
            line_requests.append((product, Decimal(str(entry["quantity"])), entry.get("fulfilment_preference", "delivery")))
    else:
        cart = db.scalar(select(Cart).where(Cart.user_id == buyer.id))
        if not cart or not cart.items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your shopping cart is empty.")
        for ci in cart.items:
            product = db.scalar(
                select(Product)
                .options(joinedload(Product.inventory), joinedload(Product.images), joinedload(Product.farm), joinedload(Product.farmer).joinedload(FarmerProfile.user))
                .where(Product.id == ci.product_id)
            )
            if not product:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product #{ci.product_id} no longer exists.")
            line_requests.append((product, Decimal(ci.quantity), ci.fulfilment_preference))

    # Group by (farmer_id, farm_id)
    grouped: dict[tuple[int, int], list[tuple[Product, Decimal, str]]] = defaultdict(list)
    for product, qty, pref in line_requests:
        if product.listing_status != "active":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"'{product.name}' is currently unavailable ({product.listing_status}).",
            )
        if product.farmer and product.farmer.user_id == buyer.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"You cannot purchase your own listed product ('{product.name}').",
            )
        if qty < Decimal(product.min_order_qty):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Minimum order quantity for '{product.name}' is {product.min_order_qty} {product.unit}.",
            )
        if product.max_order_qty is not None and qty > Decimal(product.max_order_qty):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Maximum order quantity for '{product.name}' is {product.max_order_qty} {product.unit}.",
            )
        if not product.inventory or Decimal(product.inventory.available_quantity) < qty:
            avail = product.inventory.available_quantity if product.inventory else 0
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient stock for '{product.name}'. Requested {qty}, available {avail}.",
            )
        grouped[(product.farmer_id, product.farm_id)].append((product, qty, pref))

    commission_pct, fixed_fee, tax_pct = get_financial_settings(db)
    buyer_pincode = str(shipping_address.get("pincode", "")).strip()
    fulfilment_map = fulfilment_by_farmer or {}

    now_iso = datetime.now(timezone.utc).isoformat()
    group_number = f"CC-GRP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    group = CheckoutGroup(
        group_number=group_number,
        buyer_id=buyer.id,
        idempotency_key=idempotency_key,
        subtotal=Decimal("0.00"),
        delivery_total=Decimal("0.00"),
        platform_fee_total=Decimal("0.00"),
        tax_total=Decimal("0.00"),
        grand_total=Decimal("0.00"),
        currency="INR",
        payment_status="unpaid",
        shipping_address=shipping_address,
    )
    db.add(group)
    db.flush()

    total_sub = Decimal("0.00")
    total_del = Decimal("0.00")
    total_fee = Decimal("0.00")
    total_tax = Decimal("0.00")

    for (farmer_id, farm_id), entries in grouped.items():
        farm = db.get(Farm, farm_id)
        farmer = db.get(FarmerProfile, farmer_id)
        if not farm or not farmer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm or farmer profile missing.")

        chosen_fulfilment = fulfilment_map.get(str(farmer_id)) or entries[0][2] or "delivery"

        order_subtotal = Decimal("0.00")
        prepared_items = []
        for product, qty, _ in entries:
            unit_price = resolve_effective_unit_price(product, qty)
            line_total = money(unit_price * qty)
            order_subtotal += line_total
            prepared_items.append((product, qty, unit_price, line_total))

        svc = check_farm_serviceability(
            farm,
            buyer_pincode=buyer_pincode,
            fulfilment_method=chosen_fulfilment,
            subtotal=order_subtotal,
        )
        if not svc.serviceable:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=svc.message)

        order_delivery = money(svc.delivery_fee)
        order_tax = money((order_subtotal * tax_pct) / Decimal("100")) if tax_pct > 0 else Decimal("0.00")
        order_commission = money((order_subtotal * commission_pct) / Decimal("100") + fixed_fee)
        order_total = money(order_subtotal + order_delivery + order_tax)
        farmer_net = max(Decimal("0.00"), money(order_subtotal + order_delivery - order_commission))

        order_number = f"CC-ORD-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        order = Order(
            order_number=order_number,
            checkout_group_id=group.id,
            buyer_id=buyer.id,
            farmer_id=farmer_id,
            farm_id=farm_id,
            fulfilment_method=chosen_fulfilment,
            order_status="pending_acceptance",
            payment_status="unpaid",
            subtotal=order_subtotal,
            delivery_fee=order_delivery,
            platform_fee=Decimal("0.00"),
            tax_amount=order_tax,
            total_amount=order_total,
            commission_amount=order_commission,
            farmer_net_amount=farmer_net,
            shipping_address_snapshot=shipping_address,
            buyer_notes=buyer_notes,
            status_history=[
                {
                    "status": "pending_acceptance",
                    "timestamp": now_iso,
                    "actor_id": buyer.id,
                    "actor_role": buyer.role,
                    "note": "Order placed via multi-farmer CropCart checkout.",
                }
            ],
        )
        db.add(order)
        db.flush()

        for product, qty, unit_price, line_total in prepared_items:
            reservation = reserve_stock_atomic(
                db,
                product_id=product.id,
                quantity=qty,
                checkout_group_id=group.id,
                buyer_id=buyer.id,
            )
            primary_img = next((img.image_url for img in product.images if img.is_primary), None)
            if not primary_img and product.images:
                primary_img = product.images[0].image_url

            farmer_name = farmer.user.full_name if farmer.user else farm.farm_name
            oi = OrderItem(
                order_id=order.id,
                product_id=product.id,
                product_name_snapshot=product.name,
                variety_snapshot=product.variety,
                unit_snapshot=product.unit,
                grade_snapshot=product.farmer_confirmed_grade or product.ai_grade,
                farmer_name_snapshot=farmer_name,
                image_url_snapshot=primary_img,
                quantity=qty,
                unit_price_snapshot=unit_price,
                line_total=line_total,
                reservation_id=reservation.id,
            )
            db.add(oi)
            product.order_count += 1

        db.add(
            CommissionRecord(
                order_id=order.id,
                farmer_id=farmer_id,
                gross_order_value=order_subtotal,
                commission_rate_pct=commission_pct,
                fixed_fee=fixed_fee,
                commission_amount=order_commission,
                farmer_net_amount=farmer_net,
                tax_amount=order_tax,
            )
        )
        db.add(
            DeliveryRecord(
                order_id=order.id,
                fulfilment_method=chosen_fulfilment,
                logistics_provider=svc.logistics_provider,
                serviceable_pincode=buyer_pincode or farm.pincode,
                estimated_prep_hours=svc.estimated_prep_hours,
                pickup_instructions=(
                    f"Collect from {farm.farm_name}, {farm.village or farm.district} ({farm.pincode})"
                    if chosen_fulfilment == "pickup"
                    else None
                ),
                tracking_note="Awaiting farmer acceptance.",
            )
        )

        NotificationService.notify(
            db,
            user_id=farmer.user_id,
            notif_type="new_order",
            title=f"New order {order.order_number}",
            message=f"You received an order worth ₹{order.total_amount} ({chosen_fulfilment}). Review and accept in Orders.",
            link_url=f"/farmer/orders",
            metadata={"order_id": order.id, "order_number": order.order_number},
        )

        total_sub += order_subtotal
        total_del += order_delivery
        total_tax += order_tax

    group.subtotal = money(total_sub)
    group.delivery_total = money(total_del)
    group.platform_fee_total = money(total_fee)
    group.tax_total = money(total_tax)
    group.grand_total = money(total_sub + total_del + total_fee + total_tax)

    if clear_cart and explicit_items is None:
        cart = db.scalar(select(Cart).where(Cart.user_id == buyer.id))
        if cart:
            for ci in list(cart.items):
                db.delete(ci)

    NotificationService.notify(
        db,
        user_id=buyer.id,
        notif_type="checkout_created",
        title=f"Checkout {group.group_number} created",
        message=f"Created {len(grouped)} farmer order(s) totaling ₹{group.grand_total}. Complete payment to confirm.",
        link_url=f"/buyer/orders",
        metadata={"checkout_group_id": group.id},
    )

    db.flush()
    return group
