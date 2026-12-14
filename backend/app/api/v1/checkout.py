from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.deps import require_roles
from app.core.security import get_client_ip, rate_limiter
from app.db.session import get_db
from app.models.commerce import CheckoutGroup, Order
from app.models.user import User
from app.schemas.cart_order import CheckoutCreateRequest
from app.services.checkout import execute_multi_farmer_checkout
from app.services.inventory import release_expired_reservations

router = APIRouter(prefix="/checkout", tags=["Multi-Farmer Checkout"])
settings = get_settings()


def _serialize_checkout_group(group: CheckoutGroup) -> dict:
    return {
        "id": group.id,
        "group_number": group.group_number,
        "buyer_id": group.buyer_id,
        "subtotal": float(group.subtotal),
        "delivery_total": float(group.delivery_total),
        "platform_fee_total": float(group.platform_fee_total),
        "tax_total": float(group.tax_total),
        "grand_total": float(group.grand_total),
        "currency": group.currency,
        "payment_status": group.payment_status,
        "shipping_address": group.shipping_address,
        "created_at": group.created_at.isoformat(),
        "orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "farmer_id": o.farmer_id,
                "farm_id": o.farm_id,
                "fulfilment_method": o.fulfilment_method,
                "order_status": o.order_status,
                "payment_status": o.payment_status,
                "subtotal": float(o.subtotal),
                "delivery_fee": float(o.delivery_fee),
                "tax_amount": float(o.tax_amount),
                "total_amount": float(o.total_amount),
                "items": [
                    {
                        "id": i.id,
                        "product_id": i.product_id,
                        "product_name_snapshot": i.product_name_snapshot,
                        "unit_snapshot": i.unit_snapshot,
                        "farmer_name_snapshot": i.farmer_name_snapshot,
                        "quantity": float(i.quantity),
                        "unit_price_snapshot": float(i.unit_price_snapshot),
                        "line_total": float(i.line_total),
                    }
                    for i in o.items
                ],
            }
            for o in group.orders
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_checkout(
    payload: CheckoutCreateRequest,
    request: Request,
    idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    rate_limiter.check(f"{get_client_ip(request)}:{current_user.id}", "checkout", 20)
    idem_key = payload.idempotency_key or idempotency_key_header

    group = execute_multi_farmer_checkout(
        db,
        buyer=current_user,
        shipping_address=payload.shipping_address.model_dump(),
        fulfilment_by_farmer=payload.fulfilment_by_farmer,
        buyer_notes=payload.buyer_notes,
        idempotency_key=idem_key,
    )
    db.commit()

    loaded = db.scalar(
        select(CheckoutGroup)
        .options(joinedload(CheckoutGroup.orders).joinedload(Order.items))
        .where(CheckoutGroup.id == group.id)
    )
    return _serialize_checkout_group(loaded)


@router.get("/groups")
def list_my_checkout_groups(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    groups = db.scalars(
        select(CheckoutGroup)
        .options(joinedload(CheckoutGroup.orders).joinedload(Order.items))
        .where(CheckoutGroup.buyer_id == current_user.id)
        .order_by(CheckoutGroup.created_at.desc())
    ).unique().all()
    return [_serialize_checkout_group(g) for g in groups]


@router.get("/groups/{group_id}")
def get_checkout_group(
    group_id: int,
    current_user: User = Depends(require_roles("buyer", "admin")),
    db: Session = Depends(get_db),
):
    group = db.scalar(
        select(CheckoutGroup)
        .options(joinedload(CheckoutGroup.orders).joinedload(Order.items))
        .where(CheckoutGroup.id == group_id)
    )
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checkout group not found.")
    if current_user.role != "admin" and group.buyer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return _serialize_checkout_group(group)


@router.post("/release-expired-reservations")
def release_expired(
    current_user: User = Depends(require_roles("admin", "buyer", "farmer")),
    db: Session = Depends(get_db),
):
    released = release_expired_reservations(db)
    db.commit()
    return {"released_count": released}
