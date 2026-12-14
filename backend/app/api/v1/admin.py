import csv
import io
import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.v1.engagement import _recalculate_farmer_rating
from app.api.v1.farmer import serialize_product
from app.core.audit import record_audit_log
from app.core.deps import require_roles
from app.core.security import get_client_ip
from app.db.session import get_db
from app.models.catalog import Category, Product
from app.models.commerce import Order
from app.models.engagement import Dispute, Review, SupportTicket
from app.models.finance import FarmerPayout, Payment, Refund
from app.models.system import AuditLog, PlatformSetting
from app.models.user import FarmerProfile, User
from app.schemas.admin import (
    CategoryCreateUpdateRequest,
    CommissionConfigUpdate,
    DeliveryConfigUpdate,
    DisputeResolutionRequest,
    ProductModerationRequest,
    RefundResolutionRequest,
    SupportTicketUpdateRequest,
    TaxConfigUpdate,
    UserSuspensionRequest,
    VerificationReviewRequest,
)
from app.services.inventory import restore_inventory_for_order_items
from app.services.notifications import NotificationService
from app.services.payment_provider import get_payment_gateway

router = APIRouter(prefix="/admin", tags=["Administration"])


def _upsert_setting(db: Session, key: str, value_json: dict, description: str, admin_id: int) -> None:
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == key))
    if not row:
        row = PlatformSetting(key=key, value_json=value_json, description=description, updated_by=admin_id)
        db.add(row)
    else:
        row.value_json = value_json
        row.description = description
        row.updated_by = admin_id


@router.get("/dashboard")
def admin_dashboard(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    farmers = db.scalars(select(FarmerProfile)).all()
    buyers_count = db.scalar(select(func.count()).select_from(User).where(User.role == "buyer", User.deleted_at.is_(None))) or 0
    active_products = db.scalar(select(func.count()).select_from(Product).where(Product.listing_status == "active")) or 0
    pending_products = db.scalar(select(func.count()).select_from(Product).where(Product.listing_status == "pending_moderation")) or 0
    orders = db.scalars(select(Order)).all()
    refunds = db.scalars(select(Refund)).all()
    open_disputes = db.scalar(select(func.count()).select_from(Dispute).where(Dispute.status.in_(["open", "under_review"]))) or 0
    open_tickets = db.scalar(select(func.count()).select_from(SupportTicket).where(SupportTicket.status.in_(["open", "in_progress", "waiting_for_user"]))) or 0

    gmv = sum((Decimal(o.total_amount) for o in orders if o.order_status not in ("cancelled", "rejected")), Decimal("0.00"))
    platform_rev = sum((Decimal(o.commission_amount) for o in orders if o.order_status not in ("cancelled", "rejected")), Decimal("0.00"))
    refunds_total = sum((Decimal(r.amount) for r in refunds if r.status in ("approved", "processed")), Decimal("0.00"))

    # Status distribution for chart
    status_counts = {}
    for o in orders:
        status_counts[o.order_status] = status_counts.get(o.order_status, 0) + 1

    return {
        "registered_farmers": len(farmers),
        "verified_farmers": sum(1 for f in farmers if f.verification_status == "verified"),
        "pending_verifications": sum(1 for f in farmers if f.verification_status == "pending"),
        "total_buyers": buyers_count,
        "active_products": active_products,
        "pending_products": pending_products,
        "total_orders": len(orders),
        "completed_orders": sum(1 for o in orders if o.order_status in ("delivered", "completed")),
        "cancelled_orders": sum(1 for o in orders if o.order_status in ("cancelled", "rejected")),
        "gmv_inr": float(gmv),
        "platform_revenue_inr": float(platform_rev),
        "refunds_total_inr": float(refunds_total),
        "active_disputes": open_disputes,
        "open_support_tickets": open_tickets,
        "orders_by_status": [{"status": k.replace("_", " ").title(), "count": v} for k, v in status_counts.items()],
    }


@router.get("/farmers/verifications")
def list_farmer_verifications(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(FarmerProfile)
        .options(joinedload(FarmerProfile.user), joinedload(FarmerProfile.farms), joinedload(FarmerProfile.verification_documents))
        .order_by(FarmerProfile.updated_at.desc())
    )
    if status_filter:
        stmt = stmt.where(FarmerProfile.verification_status == status_filter)
    farmers = db.scalars(stmt).unique().all()
    return [
        {
            "farmer_id": f.id,
            "user_id": f.user_id,
            "full_name": f.user.full_name,
            "phone": f.user.phone,
            "email": f.user.email,
            "village": f.village,
            "district": f.district,
            "state": f.state,
            "pincode": f.pincode,
            "verification_status": f.verification_status,
            "verification_notes": f.verification_notes,
            "onboarding_completed": f.onboarding_completed,
            "farms": [{"id": fm.id, "farm_name": fm.farm_name, "size_acres": float(fm.size_acres) if fm.size_acres else None} for fm in f.farms],
            "documents": [
                {
                    "id": d.id,
                    "doc_type": d.doc_type,
                    "original_filename": d.original_filename,
                    "mime_type": d.mime_type,
                    "status": d.status,
                    "download_url": f"/api/v1/storage/private/verification/{d.id}",
                }
                for d in f.verification_documents
            ],
        }
        for f in farmers
    ]


@router.post("/farmers/{farmer_id}/verify")
def review_farmer_verification(
    farmer_id: int,
    payload: VerificationReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    fp = db.scalar(
        select(FarmerProfile)
        .options(joinedload(FarmerProfile.user), joinedload(FarmerProfile.verification_documents))
        .where(FarmerProfile.id == farmer_id)
    )
    if not fp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farmer profile not found.")

    now = datetime.now(timezone.utc)
    if payload.decision == "verified":
        fp.verification_status = "verified"
        fp.verified_at = now
        fp.verified_by = current_user.id
        fp.user.is_suspended = False
        for d in fp.verification_documents:
            d.status = "approved"
            d.reviewed_by = current_user.id
            d.reviewed_at = now
    elif payload.decision == "rejected":
        fp.verification_status = "rejected"
        for d in fp.verification_documents:
            d.status = "rejected"
            d.review_notes = payload.notes
    elif payload.decision == "correction_requested":
        fp.verification_status = "rejected"
        for d in fp.verification_documents:
            d.status = "correction_requested"
            d.review_notes = payload.notes
    elif payload.decision == "suspended":
        fp.verification_status = "suspended"
        fp.user.is_suspended = True
        fp.user.suspension_reason = payload.notes
    elif payload.decision == "restored":
        fp.verification_status = "verified" if fp.verified_at else "pending"
        fp.user.is_suspended = False
        fp.user.suspension_reason = None

    fp.verification_notes = payload.notes

    NotificationService.notify(
        db,
        user_id=fp.user_id,
        notif_type="verification_update",
        title=f"Verification status: {fp.verification_status}",
        message=payload.notes,
        link_url="/farmer/verification",
    )
    record_audit_log(
        db,
        actor=current_user,
        action=f"farmer_verification_{payload.decision}",
        entity_type="farmer_profile",
        entity_id=fp.id,
        details={"notes": payload.notes},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"farmer_id": fp.id, "verification_status": fp.verification_status}


@router.get("/users")
def list_users(
    role: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    stmt = select(User).where(User.deleted_at.is_(None)).order_by(User.created_at.desc())
    if role:
        stmt = stmt.where(User.role == role)
    if q:
        term = q.strip().lower()
        stmt = stmt.where(func.lower(User.full_name).contains(term) | func.lower(User.phone).contains(term))
    users = db.scalars(stmt).all()
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "phone": u.phone,
            "email": u.email,
            "role": u.role,
            "buyer_type": u.buyer_type,
            "is_active": u.is_active,
            "is_suspended": u.is_suspended,
            "suspension_reason": u.suspension_reason,
            "created_at": u.created_at.isoformat(),
        }
        for u in users
    ]


@router.post("/users/{user_id}/suspend")
def toggle_user_suspension(
    user_id: int,
    payload: UserSuspensionRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.id == current_user.id or target.role == "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot suspend the sole administrator.")

    target.is_suspended = payload.suspend
    target.suspension_reason = payload.reason if payload.suspend else None
    record_audit_log(
        db,
        actor=current_user,
        action="user_suspended" if payload.suspend else "user_restored",
        entity_type="user",
        entity_id=target.id,
        details={"reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": target.id, "is_suspended": target.is_suspended}


@router.get("/products")
def list_all_products_admin(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Product)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.images),
            joinedload(Product.category),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .order_by(Product.created_at.desc())
    )
    if status_filter:
        stmt = stmt.where(Product.listing_status == status_filter)
    products = db.scalars(stmt).unique().all()
    return [serialize_product(p) for p in products]


@router.post("/products/{product_id}/moderate")
def moderate_product(
    product_id: int,
    payload: ProductModerationRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    product = db.scalar(select(Product).options(joinedload(Product.farmer)).where(Product.id == product_id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    product.listing_status = payload.decision
    product.moderation_notes = payload.notes
    if payload.certification_verified is not None:
        product.certification_verified = payload.certification_verified

    if product.farmer:
        NotificationService.notify(
            db,
            user_id=product.farmer.user_id,
            notif_type="product_moderation",
            title=f"Product '{product.name}' is now {payload.decision}",
            message=payload.notes or f"Listing status updated to {payload.decision}.",
            link_url="/farmer/products",
        )
    record_audit_log(
        db,
        actor=current_user,
        action=f"product_moderated_{payload.decision}",
        entity_type="product",
        entity_id=product.id,
        details={"notes": payload.notes, "cert_verified": payload.certification_verified},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": product.id, "listing_status": product.listing_status}


@router.get("/categories")
def admin_list_categories(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return db.scalars(select(Category).order_by(Category.sort_order)).all()


@router.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreateUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-")
    cat = Category(
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
        icon_name=payload.icon_name,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.patch("/categories/{cat_id}")
def update_category(
    cat_id: int,
    payload: CategoryCreateUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    cat = db.get(Category, cat_id)
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    cat.name = payload.name.strip()
    cat.description = payload.description
    cat.icon_name = payload.icon_name
    cat.sort_order = payload.sort_order
    cat.is_active = payload.is_active
    db.commit()
    db.refresh(cat)
    return cat


@router.get("/payments")
def admin_list_payments(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    payments = db.scalars(select(Payment).order_by(Payment.created_at.desc())).all()
    return [
        {
            "id": p.id,
            "checkout_group_id": p.checkout_group_id,
            "buyer_id": p.buyer_id,
            "provider": p.provider,
            "provider_payment_id": p.provider_payment_id,
            "amount": float(p.amount),
            "status": p.status,
            "is_simulated": p.is_simulated,
            "created_at": p.created_at.isoformat(),
        }
        for p in payments
    ]


@router.get("/refunds")
def admin_list_refunds(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    refunds = db.scalars(select(Refund).order_by(Refund.created_at.desc())).all()
    return [
        {
            "id": r.id,
            "payment_id": r.payment_id,
            "order_id": r.order_id,
            "amount": float(r.amount),
            "reason": r.reason,
            "status": r.status,
            "is_simulated": r.is_simulated,
            "provider_refund_id": r.provider_refund_id,
            "notes": r.notes,
            "created_at": r.created_at.isoformat(),
        }
        for r in refunds
    ]


@router.post("/refunds/{refund_id}/resolve")
def resolve_refund(
    refund_id: int,
    payload: RefundResolutionRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    refund = db.get(Refund, refund_id)
    if not refund:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Refund not found.")

    order = db.scalar(select(Order).options(joinedload(Order.items)).where(Order.id == refund.order_id))
    payment = db.get(Payment, refund.payment_id)

    refund.approved_by = current_user.id
    refund.notes = payload.notes
    refund.status = payload.status

    if payload.status in ("approved", "processed") and payment:
        gateway = get_payment_gateway()
        prov_id, prov_status = gateway.refund_payment(
            provider_payment_id=payment.provider_payment_id or "demo",
            amount=Decimal(refund.amount),
            reason=refund.reason,
        )
        refund.provider_refund_id = prov_id
        refund.status = prov_status
        refund.processed_at = datetime.now(timezone.utc)
        if order:
            order.payment_status = "refunded" if Decimal(refund.amount) >= Decimal(order.total_amount) else "partially_refunded"
            restore_inventory_for_order_items(db, order)
            NotificationService.notify(
                db,
                user_id=order.buyer_id,
                notif_type="refund_processed",
                title=f"Simulated refund processed for {order.order_number}",
                message=f"Demo refund of ₹{refund.amount} recorded ({prov_id}).",
                link_url="/buyer/orders",
            )
        payment.status = "refunded" if Decimal(refund.amount) >= Decimal(payment.amount) else "partially_refunded"

    record_audit_log(
        db,
        actor=current_user,
        action=f"refund_{refund.status}",
        entity_type="refund",
        entity_id=refund.id,
        details={"amount": float(refund.amount), "notes": payload.notes},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": refund.id, "status": refund.status, "provider_refund_id": refund.provider_refund_id}


@router.get("/payouts")
def admin_list_payouts(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    payouts = db.scalars(select(FarmerPayout).order_by(FarmerPayout.created_at.desc())).all()
    return [
        {
            "id": p.id,
            "farmer_id": p.farmer_id,
            "order_id": p.order_id,
            "gross_amount": float(p.gross_amount),
            "commission_deducted": float(p.commission_deducted),
            "net_amount": float(p.net_amount),
            "status": p.status,
            "is_simulated": p.is_simulated,
            "reference_code": p.reference_code,
            "created_at": p.created_at.isoformat(),
        }
        for p in payouts
    ]


@router.post("/payouts/{payout_id}/settle")
def settle_demo_payout(
    payout_id: int,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    payout = db.get(FarmerPayout, payout_id)
    if not payout:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payout not found.")
    payout.status = "demo_settled"
    payout.settled_at = datetime.now(timezone.utc)
    payout.notes = "Demo payout marked settled by administrator (simulated ledger only)."

    farmer = db.get(FarmerProfile, payout.farmer_id)
    if farmer:
        NotificationService.notify(
            db,
            user_id=farmer.user_id,
            notif_type="payout_settled",
            title=f"Demo payout settled (₹{payout.net_amount})",
            message=f"Simulated ledger payout {payout.reference_code} marked as demo_settled.",
            link_url="/farmer/earnings",
        )
    record_audit_log(
        db,
        actor=current_user,
        action="payout_demo_settled",
        entity_type="farmer_payout",
        entity_id=payout.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": payout.id, "status": payout.status}


@router.get("/settings")
def get_platform_settings(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(PlatformSetting)).all()
    data = {r.key: r.value_json for r in rows}
    data.setdefault("commission_config", {"percentage": 0.0, "fixed_fee": 0.0})
    data.setdefault("tax_config", {"enabled": False, "rate_pct": 0.0, "label": "Configured Tax"})
    data.setdefault("delivery_config", {"default_radius_km": 35, "max_delivery_fee": 250.0, "reservation_ttl_minutes": 15})
    return data


@router.put("/settings/commission")
def update_commission_config(
    payload: CommissionConfigUpdate,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    _upsert_setting(
        db,
        "commission_config",
        {"percentage": float(payload.percentage), "fixed_fee": float(payload.fixed_fee)},
        "Marketplace percentage and fixed transaction commission.",
        current_user.id,
    )
    record_audit_log(
        db,
        actor=current_user,
        action="commission_config_updated",
        entity_type="platform_setting",
        details=payload.model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Commission configuration updated."}


@router.put("/settings/tax")
def update_tax_config(
    payload: TaxConfigUpdate,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    _upsert_setting(
        db,
        "tax_config",
        {"enabled": payload.enabled, "rate_pct": float(payload.rate_pct), "label": payload.label},
        "Optional configured tax percentage.",
        current_user.id,
    )
    record_audit_log(
        db,
        actor=current_user,
        action="tax_config_updated",
        entity_type="platform_setting",
        details=payload.model_dump(mode="json"),
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Tax configuration updated."}


@router.put("/settings/delivery")
def update_delivery_config(
    payload: DeliveryConfigUpdate,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    _upsert_setting(
        db,
        "delivery_config",
        {
            "default_radius_km": payload.default_radius_km,
            "max_delivery_fee": float(payload.max_delivery_fee),
            "reservation_ttl_minutes": payload.reservation_ttl_minutes,
        },
        "Default delivery and inventory reservation settings.",
        current_user.id,
    )
    db.commit()
    return {"message": "Delivery settings updated."}


@router.patch("/support-tickets/{ticket_id}")
def update_support_ticket_admin(
    ticket_id: int,
    payload: SupportTicketUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ticket = db.get(SupportTicket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support ticket not found.")
    ticket.status = payload.status
    ticket.assigned_admin_id = current_user.id
    if payload.admin_response is not None:
        ticket.admin_response = payload.admin_response
    if payload.resolution_notes is not None:
        ticket.resolution_notes = payload.resolution_notes

    NotificationService.notify(
        db,
        user_id=ticket.user_id,
        notif_type="support_update",
        title=f"Support ticket {ticket.ticket_number}: {ticket.status}",
        message=payload.admin_response or "An administrator updated your support ticket.",
        link_url="/support",
    )
    record_audit_log(
        db,
        actor=current_user,
        action="support_ticket_updated",
        entity_type="support_ticket",
        entity_id=ticket.id,
        details={"status": ticket.status},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": ticket.id, "status": ticket.status}


@router.post("/disputes/{dispute_id}/resolve")
def resolve_dispute(
    dispute_id: int,
    payload: DisputeResolutionRequest,
    request: Request,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    dispute = db.get(Dispute, dispute_id)
    if not dispute:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found.")

    dispute.status = payload.status
    dispute.refund_eligible = payload.refund_eligible
    dispute.recommended_refund_amount = payload.recommended_refund_amount
    dispute.admin_notes = payload.admin_notes
    dispute.resolved_by = current_user.id
    dispute.resolved_at = datetime.now(timezone.utc)

    order = db.scalar(select(Order).options(joinedload(Order.items)).where(Order.id == dispute.order_id))
    if order and payload.execute_demo_refund and payload.refund_eligible:
        payment = db.scalar(select(Payment).where(Payment.checkout_group_id == order.checkout_group_id, Payment.status == "paid"))
        amt = payload.recommended_refund_amount or Decimal(order.total_amount)
        if payment:
            rf = Refund(
                payment_id=payment.id,
                order_id=order.id,
                requested_by=dispute.raised_by,
                approved_by=current_user.id,
                amount=amt,
                reason=f"Dispute {dispute.dispute_number} resolution",
                status="processed",
                is_simulated=payment.is_simulated,
                provider_refund_id=f"demo_rfnd_dsp_{dispute.id}",
                notes=payload.admin_notes,
                processed_at=datetime.now(timezone.utc),
            )
            db.add(rf)
            order.payment_status = "refunded"
            order.order_status = "cancelled"
            restore_inventory_for_order_items(db, order)

    for uid in {dispute.raised_by, dispute.against_user_id}:
        NotificationService.notify(
            db,
            user_id=uid,
            notif_type="dispute_resolved",
            title=f"Dispute {dispute.dispute_number} updated ({dispute.status})",
            message=payload.admin_notes,
            link_url="/support",
        )
    record_audit_log(
        db,
        actor=current_user,
        action="dispute_resolved",
        entity_type="dispute",
        entity_id=dispute.id,
        details={"status": dispute.status, "refund_eligible": payload.refund_eligible},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": dispute.id, "status": dispute.status}


@router.get("/reviews")
def admin_list_reviews(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    reviews = db.scalars(select(Review).order_by(Review.created_at.desc())).all()
    return [
        {
            "id": r.id,
            "product_id": r.product_id,
            "farmer_id": r.farmer_id,
            "rating": r.rating,
            "comment": r.comment,
            "is_reported": r.is_reported,
            "report_reason": r.report_reason,
            "moderation_status": r.moderation_status,
            "created_at": r.created_at.isoformat(),
        }
        for r in reviews
    ]


@router.patch("/reviews/{review_id}/moderate")
def moderate_review(
    review_id: int,
    moderation_status: str = Query(pattern="^(visible|hidden|flagged)$"),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    review.moderation_status = moderation_status
    _recalculate_farmer_rating(db, review.farmer_id)
    db.commit()
    return {"id": review.id, "moderation_status": review.moderation_status}


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=300),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()
    return [
        {
            "id": l.id,
            "actor_id": l.actor_id,
            "actor_role": l.actor_role,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details_json,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@router.get("/analytics/export.csv")
def export_orders_csv(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    orders = db.scalars(select(Order).order_by(Order.created_at.desc())).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Order Number", "Buyer ID", "Farmer ID", "Status", "Payment Status", "Subtotal INR", "Delivery INR", "Total INR", "Commission INR", "Farmer Net INR", "Created At UTC"])
    for o in orders:
        writer.writerow([
            o.order_number,
            o.buyer_id,
            o.farmer_id,
            o.order_status,
            o.payment_status,
            f"{o.subtotal:.2f}",
            f"{o.delivery_fee:.2f}",
            f"{o.total_amount:.2f}",
            f"{o.commission_amount:.2f}",
            f"{o.farmer_net_amount:.2f}",
            o.created_at.isoformat(),
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="cropcart-orders-analytics.csv"'},
    )
