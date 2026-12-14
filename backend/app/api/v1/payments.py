import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit_log
from app.core.deps import get_current_user, require_roles
from app.core.security import get_client_ip
from app.db.session import get_db
from app.models.commerce import CheckoutGroup, Order
from app.models.finance import FarmerPayout, Payment, Refund
from app.models.user import FarmerProfile, User
from app.schemas.cart_order import DemoPaymentExecuteRequest, RefundRequestCreate
from app.services.inventory import convert_group_reservations_to_sold, release_expired_reservations
from app.services.notifications import NotificationService
from app.services.payment_provider import RazorpayGateway, get_payment_gateway

router = APIRouter(prefix="/payments", tags=["Payments & Refunds"])


@router.post("/demo/pay")
def execute_demo_payment(
    payload: DemoPaymentExecuteRequest,
    request: Request,
    idempotency_key_header: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    idem_key = payload.idempotency_key or idempotency_key_header
    if idem_key:
        existing = db.scalar(
            select(Payment).where(Payment.idempotency_key == idem_key, Payment.buyer_id == current_user.id)
        )
        if existing:
            return {
                "payment_id": existing.id,
                "status": existing.status,
                "is_simulated": existing.is_simulated,
                "provider": existing.provider,
                "provider_payment_id": existing.provider_payment_id,
                "amount": float(existing.amount),
                "message": "Idempotent replay of recorded payment.",
            }

    release_expired_reservations(db)

    group = db.scalar(
        select(CheckoutGroup)
        .options(joinedload(CheckoutGroup.orders))
        .where(CheckoutGroup.id == payload.checkout_group_id)
    )
    if not group or group.buyer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checkout group not found.")

    if group.payment_status == "paid":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This checkout group is already paid.")

    gateway = get_payment_gateway()
    attempt = gateway.process_payment(
        amount=Decimal(group.grand_total),
        currency=group.currency,
        reference=group.group_number,
        simulate_outcome=payload.outcome,
    )

    now = datetime.now(timezone.utc)
    payment = Payment(
        checkout_group_id=group.id,
        buyer_id=current_user.id,
        provider=attempt.provider,
        provider_order_id=attempt.provider_order_id,
        provider_payment_id=attempt.provider_payment_id,
        idempotency_key=idem_key,
        amount=group.grand_total,
        currency=group.currency,
        status=attempt.status,
        is_simulated=attempt.is_simulated,
        method_label=payload.method_label,
        failure_reason=attempt.failure_reason,
        metadata_json={"simulated_outcome": payload.outcome, "group_number": group.group_number},
        paid_at=now if attempt.status == "paid" else None,
    )
    db.add(payment)
    db.flush()

    if attempt.status == "paid":
        group.payment_status = "paid"
        convert_group_reservations_to_sold(db, group.id)

        for ord_row in group.orders:
            ord_row.payment_status = "paid"
            hist = list(ord_row.status_history or [])
            hist.append(
                {
                    "status": ord_row.order_status,
                    "timestamp": now.isoformat(),
                    "actor_id": current_user.id,
                    "actor_role": "buyer",
                    "note": "Simulated demo payment confirmed (no real funds transferred).",
                }
            )
            ord_row.status_history = hist

            # Create demo farmer payout ledger entry
            existing_payout = db.scalar(select(FarmerPayout).where(FarmerPayout.order_id == ord_row.id))
            if not existing_payout:
                db.add(
                    FarmerPayout(
                        farmer_id=ord_row.farmer_id,
                        order_id=ord_row.id,
                        gross_amount=Decimal(ord_row.subtotal) + Decimal(ord_row.delivery_fee),
                        commission_deducted=ord_row.commission_amount,
                        net_amount=ord_row.farmer_net_amount,
                        status="pending",
                        is_simulated=True,
                        reference_code=f"CC-PAYOUT-{uuid.uuid4().hex[:8].upper()}",
                        notes="Demo ledger record created upon simulated payment.",
                    )
                )

            farmer = db.get(FarmerProfile, ord_row.farmer_id)
            if farmer:
                NotificationService.notify(
                    db,
                    user_id=farmer.user_id,
                    notif_type="payment_received",
                    title=f"Payment recorded for {ord_row.order_number}",
                    message=f"Simulated demo payment of ₹{ord_row.total_amount} recorded. Please accept/process the order.",
                    link_url="/farmer/orders",
                )

        NotificationService.notify(
            db,
            user_id=current_user.id,
            notif_type="payment_success",
            title=f"Demo payment confirmed (₹{group.grand_total})",
            message=f"Simulated payment {payment.provider_payment_id} recorded for {group.group_number}.",
            link_url="/buyer/orders",
        )
    else:
        group.payment_status = "failed"
        for ord_row in group.orders:
            ord_row.payment_status = "failed"
        NotificationService.notify(
            db,
            user_id=current_user.id,
            notif_type="payment_failed",
            title=f"Simulated payment failed for {group.group_number}",
            message=attempt.failure_reason or "Payment simulation failed. You may retry payment.",
            link_url="/buyer/orders",
        )

    record_audit_log(
        db,
        actor=current_user,
        action=f"demo_payment_{attempt.status}",
        entity_type="payment",
        entity_id=payment.id,
        details={"checkout_group_id": group.id, "amount": float(group.grand_total), "is_simulated": True},
        ip_address=get_client_ip(request),
    )
    db.commit()

    return {
        "payment_id": payment.id,
        "checkout_group_id": group.id,
        "group_number": group.group_number,
        "status": payment.status,
        "is_simulated": payment.is_simulated,
        "provider": payment.provider,
        "provider_order_id": payment.provider_order_id,
        "provider_payment_id": payment.provider_payment_id,
        "amount": float(payment.amount),
        "currency": payment.currency,
        "failure_reason": payment.failure_reason,
        "disclaimer": "Simulated demo payment — no actual money was charged or transferred.",
    }


@router.get("/history")
def get_my_payment_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Payment).order_by(Payment.created_at.desc())
    if current_user.role != "admin":
        stmt = stmt.where(Payment.buyer_id == current_user.id)
    payments = db.scalars(stmt).all()
    return [
        {
            "id": p.id,
            "checkout_group_id": p.checkout_group_id,
            "provider": p.provider,
            "provider_payment_id": p.provider_payment_id,
            "amount": float(p.amount),
            "currency": p.currency,
            "status": p.status,
            "is_simulated": p.is_simulated,
            "method_label": p.method_label,
            "failure_reason": p.failure_reason,
            "paid_at": p.paid_at.isoformat() if p.paid_at else None,
            "created_at": p.created_at.isoformat(),
        }
        for p in payments
    ]


@router.post("/refunds/request", status_code=status.HTTP_201_CREATED)
def request_refund(
    payload: RefundRequestCreate,
    current_user: User = Depends(require_roles("buyer", "farmer")),
    db: Session = Depends(get_db),
):
    order = db.get(Order, payload.order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    if current_user.role == "buyer" and order.buyer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized.")
    if current_user.role == "farmer":
        fp = db.scalar(select(FarmerProfile).where(FarmerProfile.user_id == current_user.id))
        if not fp or order.farmer_id != fp.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized.")

    if order.payment_status != "paid":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only paid orders are eligible for refund requests.")

    payment = db.scalar(
        select(Payment).where(Payment.checkout_group_id == order.checkout_group_id, Payment.status == "paid")
    )
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Paid payment record not found.")

    req_amount = payload.amount if payload.amount is not None else Decimal(order.total_amount)
    if req_amount > Decimal(order.total_amount):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Refund amount cannot exceed order total.")

    refund = Refund(
        payment_id=payment.id,
        order_id=order.id,
        requested_by=current_user.id,
        amount=req_amount,
        reason=payload.reason,
        status="pending",
        is_simulated=payment.is_simulated,
    )
    db.add(refund)
    db.commit()
    db.refresh(refund)
    return {
        "id": refund.id,
        "status": refund.status,
        "amount": float(refund.amount),
        "is_simulated": refund.is_simulated,
        "message": "Refund request submitted for admin review.",
    }


@router.post("/webhooks/razorpay")
async def razorpay_webhook(request: Request, db: Session = Depends(get_db)):
    signature = request.headers.get("X-Razorpay-Signature", "")
    body = await request.body()
    if not RazorpayGateway.verify_webhook_signature(body, signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Razorpay webhook signature.")
    return {"status": "verified"}
