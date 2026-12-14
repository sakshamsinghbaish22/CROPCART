from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit_log
from app.core.deps import get_current_user
from app.core.security import get_client_ip
from app.db.session import get_db
from app.models.commerce import Order
from app.models.finance import DeliveryRecord, FarmerPayout, Payment, Refund
from app.models.user import Farm, FarmerProfile, User
from app.schemas.cart_order import OrderOut, OrderStatusTransitionRequest
from app.services.inventory import restore_inventory_for_order_items
from app.services.notifications import NotificationService

router = APIRouter(prefix="/orders", tags=["Orders"])


def _can_access_order(db: Session, user: User, order: Order) -> bool:
    if user.role == "admin":
        return True
    if user.role == "buyer" and order.buyer_id == user.id:
        return True
    if user.role == "farmer":
        fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == user.id))
        return fp is not None and order.farmer_id == fp.id
    return False


def _serialize_order(db: Session, o: Order) -> dict:
    farmer = db.scalar(select(FarmerProfile).options(joinedload(FarmerProfile.user)).where(FarmerProfile.id == o.farmer_id))
    farm = db.get(Farm, o.farm_id)
    buyer = db.get(User, o.buyer_id)
    deliv = db.scalar(select(DeliveryRecord).where(DeliveryRecord.order_id == o.id))

    base = OrderOut.model_validate(o).model_dump()
    base["farmer_name"] = farmer.user.full_name if farmer and farmer.user else "Farmer"
    base["farm_name"] = farm.farm_name if farm else ""
    base["buyer_name"] = buyer.full_name if buyer else "Buyer"
    base["delivery_record"] = (
        {
            "fulfilment_method": deliv.fulfilment_method,
            "logistics_provider": deliv.logistics_provider,
            "serviceable_pincode": deliv.serviceable_pincode,
            "estimated_prep_hours": deliv.estimated_prep_hours,
            "pickup_instructions": deliv.pickup_instructions,
            "tracking_note": deliv.tracking_note,
            "dispatched_at": deliv.dispatched_at.isoformat() if deliv.dispatched_at else None,
            "delivered_at": deliv.delivered_at.isoformat() if deliv.delivered_at else None,
        }
        if deliv
        else None
    )
    return base


@router.get("")
def list_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Order).options(joinedload(Order.items)).order_by(Order.created_at.desc())

    if current_user.role == "buyer":
        stmt = stmt.where(Order.buyer_id == current_user.id)
    elif current_user.role == "farmer":
        fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == current_user.id))
        if not fp:
            return []
        stmt = stmt.where(Order.farmer_id == fp.id)
    elif current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized.")

    if status_filter:
        stmt = stmt.where(Order.order_status == status_filter)

    orders = db.scalars(stmt).unique().all()
    return [_serialize_order(db, o) for o in orders]


@router.get("/{order_id}")
def get_order_detail(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    o = db.scalar(select(Order).options(joinedload(Order.items)).where(Order.id == order_id))
    if not o:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if not _can_access_order(db, current_user, o):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this order.")
    return _serialize_order(db, o)


@router.post("/{order_id}/transition")
def transition_order_status(
    order_id: int,
    payload: OrderStatusTransitionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    o = db.scalar(select(Order).options(joinedload(Order.items)).where(Order.id == order_id))
    if not o:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if not _can_access_order(db, current_user, o):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to modify this order.")

    next_st = payload.next_status
    curr_st = o.order_status
    now = datetime.now(timezone.utc)

    farmer_allowed = {
        "pending_acceptance": {"accepted", "rejected"},
        "accepted": {"processing", "ready_for_pickup", "out_for_delivery"},
        "processing": {"ready_for_pickup", "out_for_delivery"},
        "ready_for_pickup": {"delivered", "completed"},
        "out_for_delivery": {"delivered"},
    }
    buyer_allowed = {
        "pending_acceptance": {"cancelled"},
        "accepted": {"cancelled"},
        "delivered": {"completed"},
        "ready_for_pickup": {"completed"},
    }

    if current_user.role == "farmer":
        if next_st not in farmer_allowed.get(curr_st, set()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Farmer cannot transition order from '{curr_st}' to '{next_st}'.",
            )
    elif current_user.role == "buyer":
        if next_st not in buyer_allowed.get(curr_st, set()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Buyer cannot transition order from '{curr_st}' to '{next_st}'.",
            )
    elif current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden.")

    o.order_status = next_st
    history = list(o.status_history or [])
    history.append(
        {
            "status": next_st,
            "timestamp": now.isoformat(),
            "actor_id": current_user.id,
            "actor_role": current_user.role,
            "note": payload.note or f"Status updated to {next_st.replace('_', ' ')}.",
        }
    )
    o.status_history = history

    deliv = db.scalar(select(DeliveryRecord).where(DeliveryRecord.order_id == o.id))
    farmer = db.get(FarmerProfile, o.farmer_id)

    if next_st == "accepted":
        o.accepted_at = now
        if deliv:
            deliv.tracking_note = payload.tracking_note or "Order accepted by farmer; preparing produce."
        NotificationService.notify(
            db,
            user_id=o.buyer_id,
            notif_type="order_accepted",
            title=f"Order {o.order_number} accepted",
            message="The farmer accepted your order and will begin preparing your produce.",
            link_url="/buyer/orders",
        )
    elif next_st == "processing" and deliv:
        deliv.tracking_note = payload.tracking_note or "Harvesting & packing in progress."
    elif next_st in ("ready_for_pickup", "out_for_delivery"):
        if deliv:
            deliv.dispatched_at = now
            deliv.tracking_note = payload.tracking_note or (
                "Ready for buyer pickup at farm." if next_st == "ready_for_pickup" else "Dispatched for delivery."
            )
        NotificationService.notify(
            db,
            user_id=o.buyer_id,
            notif_type="delivery_update",
            title=f"Order {o.order_number} {next_st.replace('_', ' ')}",
            message=deliv.tracking_note if deliv and deliv.tracking_note else f"Order is now {next_st.replace('_', ' ')}.",
            link_url="/buyer/orders",
        )
    elif next_st == "delivered":
        o.delivered_at = now
        if deliv:
            deliv.delivered_at = now
            deliv.tracking_note = payload.tracking_note or "Delivered to buyer."
        NotificationService.notify(
            db,
            user_id=o.buyer_id,
            notif_type="order_delivered",
            title=f"Order {o.order_number} delivered",
            message="Your order has been delivered. Confirm completion and leave a verified review!",
            link_url="/buyer/orders",
        )
    elif next_st == "completed":
        if not o.delivered_at:
            o.delivered_at = now
        o.completed_at = now
        if farmer:
            farmer.completed_orders_count += 1
        payout = db.scalar(select(FarmerPayout).where(FarmerPayout.order_id == o.id))
        if payout and payout.status == "pending":
            payout.status = "scheduled"
        NotificationService.notify(
            db,
            user_id=farmer.user_id if farmer else o.buyer_id,
            notif_type="order_completed",
            title=f"Order {o.order_number} completed",
            message="Buyer confirmed completion. Earnings added to your payout ledger.",
            link_url="/farmer/earnings",
        )
    elif next_st in ("rejected", "cancelled"):
        if next_st == "rejected":
            o.rejection_reason = payload.note or "Rejected by farmer."
        else:
            o.cancellation_reason = payload.note or "Cancelled by user."
            o.cancelled_by = current_user.id

        # Restore inventory atomically
        restore_inventory_for_order_items(db, o)

        # If order was paid, automatically open/create a pending refund record for traceability
        if o.payment_status == "paid":
            payment = db.scalar(
                select(Payment).where(
                    Payment.checkout_group_id == o.checkout_group_id,
                    Payment.status == "paid",
                )
            )
            if payment:
                existing_refund = db.scalar(select(Refund).where(Refund.order_id == o.id))
                if not existing_refund:
                    db.add(
                        Refund(
                            payment_id=payment.id,
                            order_id=o.id,
                            requested_by=current_user.id,
                            amount=o.total_amount,
                            reason=payload.note or f"Order {next_st} eligible for refund.",
                            status="pending",
                            is_simulated=payment.is_simulated,
                        )
                    )
            payout = db.scalar(select(FarmerPayout).where(FarmerPayout.order_id == o.id))
            if payout:
                payout.status = "on_hold"
                payout.notes = f"Order {next_st}; payout cancelled/held."

        target_uid = o.buyer_id if next_st == "rejected" else (farmer.user_id if farmer else o.buyer_id)
        NotificationService.notify(
            db,
            user_id=target_uid,
            notif_type=f"order_{next_st}",
            title=f"Order {o.order_number} {next_st}",
            message=payload.note or f"Order was {next_st}. Inventory restored.",
            link_url="/buyer/orders" if target_uid == o.buyer_id else "/farmer/orders",
        )

    record_audit_log(
        db,
        actor=current_user,
        action=f"order_transition_{next_st}",
        entity_type="order",
        entity_id=o.id,
        details={"from": curr_st, "to": next_st, "note": payload.note},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(o)
    return _serialize_order(db, o)
