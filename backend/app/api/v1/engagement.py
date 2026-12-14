import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.catalog import Product
from app.models.commerce import Order
from app.models.engagement import (
    Conversation,
    Dispute,
    Message,
    Notification,
    Review,
    SupportTicket,
)
from app.models.user import FarmerProfile, User
from app.schemas.engagement import (
    ConversationStartRequest,
    MessageSendRequest,
    NotificationPreferenceUpdate,
    ReviewCreateRequest,
    ReviewReportRequest,
)
from app.services.notifications import NotificationService
from app.services.storage import save_validated_upload

router = APIRouter(tags=["Reviews, Messaging, Notifications & Support"])


def _recalculate_farmer_rating(db: Session, farmer_id: int) -> None:
    reviews = db.scalars(
        select(Review).where(Review.farmer_id == farmer_id, Review.moderation_status == "visible")
    ).all()
    farmer = db.get(FarmerProfile, farmer_id)
    if not farmer:
        return
    if not reviews:
        farmer.rating_avg = Decimal("0.00")
        farmer.rating_count = 0
    else:
        avg = sum(r.rating for r in reviews) / len(reviews)
        farmer.rating_avg = Decimal(str(round(avg, 2)))
        farmer.rating_count = len(reviews)


# --- REVIEWS ---
@router.get("/reviews/product/{product_id}")
def list_product_reviews(product_id: int, db: Session = Depends(get_db)):
    reviews = db.scalars(
        select(Review)
        .where(Review.product_id == product_id, Review.moderation_status == "visible")
        .order_by(Review.created_at.desc())
    ).all()
    out = []
    for r in reviews:
        buyer = db.get(User, r.buyer_id)
        out.append(
            {
                "id": r.id,
                "rating": r.rating,
                "title": r.title,
                "comment": r.comment,
                "buyer_name": buyer.full_name if buyer else "Buyer",
                "is_verified_purchase": r.is_verified_purchase,
                "created_at": r.created_at.isoformat(),
            }
        )
    return out


@router.post("/reviews", status_code=status.HTTP_201_CREATED)
def submit_verified_review(
    payload: ReviewCreateRequest,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    order = db.scalar(
        select(Order).options(joinedload(Order.items)).where(Order.id == payload.order_id)
    )
    if not order or order.buyer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Order does not belong to your account.")

    if order.order_status not in ("delivered", "completed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only delivered or completed purchases can be reviewed as verified purchases.",
        )

    matched_item = next((i for i in order.items if i.product_id == payload.product_id), None)
    if not matched_item:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product is not part of this order.")

    duplicate = db.scalar(
        select(Review).where(
            Review.order_id == order.id,
            Review.product_id == payload.product_id,
            Review.buyer_id == current_user.id,
        )
    )
    if duplicate:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already reviewed this purchase.")

    review = Review(
        order_id=order.id,
        order_item_id=matched_item.id,
        product_id=payload.product_id,
        farmer_id=order.farmer_id,
        buyer_id=current_user.id,
        rating=payload.rating,
        title=payload.title,
        comment=payload.comment,
        is_verified_purchase=True,
    )
    db.add(review)
    db.flush()
    _recalculate_farmer_rating(db, order.farmer_id)

    farmer = db.get(FarmerProfile, order.farmer_id)
    if farmer:
        NotificationService.notify(
            db,
            user_id=farmer.user_id,
            notif_type="new_review",
            title=f"New {payload.rating}★ review received",
            message=f"{current_user.full_name} reviewed {matched_item.product_name_snapshot}.",
            link_url="/farmer/dashboard",
        )
    db.commit()
    return {"id": review.id, "is_verified_purchase": True, "message": "Review published."}


@router.post("/reviews/{review_id}/report")
def report_review(
    review_id: int,
    payload: ReviewReportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    review.is_reported = True
    review.report_reason = payload.reason
    review.moderation_status = "flagged"
    db.commit()
    return {"message": "Review flagged for moderator review."}


# --- MESSAGING ---
@router.get("/messages/conversations")
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convs = db.scalars(
        select(Conversation)
        .where(or_(Conversation.buyer_id == current_user.id, Conversation.farmer_user_id == current_user.id))
        .order_by(Conversation.last_message_at.desc().nullslast(), Conversation.created_at.desc())
    ).all()

    out = []
    for c in convs:
        other_id = c.farmer_user_id if current_user.id == c.buyer_id else c.buyer_id
        other = db.get(User, other_id)
        msgs = db.scalars(select(Message).where(Message.conversation_id == c.id).order_by(Message.created_at.desc())).all()
        unread = sum(1 for m in msgs if not m.is_read and m.sender_id != current_user.id)
        last_body = msgs[0].body if msgs else ""
        out.append(
            {
                "id": c.id,
                "subject": c.subject,
                "other_party_name": other.full_name if other else "CropCart User",
                "other_party_role": other.role if other else "user",
                "product_id": c.product_id,
                "order_id": c.order_id,
                "last_message": last_body[:140],
                "unread_count": unread,
                "last_message_at": c.last_message_at.isoformat() if c.last_message_at else c.created_at.isoformat(),
            }
        )
    return out


@router.post("/messages/conversations", status_code=status.HTTP_201_CREATED)
def start_conversation(
    payload: ConversationStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    farmer_user_id = payload.farmer_user_id
    if not farmer_user_id and payload.farmer_id:
        fp = db.get(FarmerProfile, payload.farmer_id)
        if fp:
            farmer_user_id = fp.user_id
    if not farmer_user_id and payload.product_id:
        prod = db.scalar(select(Product).options(joinedload(Product.farmer)).where(Product.id == payload.product_id))
        if prod and prod.farmer:
            farmer_user_id = prod.farmer.user_id

    if not farmer_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Recipient farmer is required.")

    if current_user.role == "buyer":
        buyer_id = current_user.id
    elif current_user.role == "farmer" and payload.order_id:
        ord_row = db.get(Order, payload.order_id)
        if not ord_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
        buyer_id = ord_row.buyer_id
        farmer_user_id = current_user.id
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid conversation participants.")

    conv = db.scalar(
        select(Conversation).where(
            Conversation.buyer_id == buyer_id,
            Conversation.farmer_user_id == farmer_user_id,
            Conversation.product_id == payload.product_id,
            Conversation.order_id == payload.order_id,
        )
    )
    now = datetime.now(timezone.utc)
    if not conv:
        conv = Conversation(
            buyer_id=buyer_id,
            farmer_user_id=farmer_user_id,
            product_id=payload.product_id,
            order_id=payload.order_id,
            subject=payload.subject,
            last_message_at=now,
        )
        db.add(conv)
        db.flush()

    msg = Message(conversation_id=conv.id, sender_id=current_user.id, body=payload.initial_message.strip())
    db.add(msg)
    conv.last_message_at = now

    recipient_id = farmer_user_id if current_user.id == buyer_id else buyer_id
    NotificationService.notify(
        db,
        user_id=recipient_id,
        notif_type="new_message",
        title=f"New message from {current_user.full_name}",
        message=payload.initial_message.strip()[:120],
        link_url="/farmer/messages" if recipient_id == farmer_user_id else "/buyer/messages",
    )
    db.commit()
    return {"conversation_id": conv.id}


@router.get("/messages/conversations/{conv_id}")
def get_conversation_messages(
    conv_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if current_user.id not in (conv.buyer_id, conv.farmer_user_id) and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant in this conversation.")

    msgs = db.scalars(select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at.asc())).all()
    now = datetime.now(timezone.utc)
    for m in msgs:
        if m.sender_id != current_user.id and not m.is_read:
            m.is_read = True
            m.read_at = now
    db.commit()

    return {
        "conversation": {
            "id": conv.id,
            "subject": conv.subject,
            "product_id": conv.product_id,
            "order_id": conv.order_id,
        },
        "messages": [
            {
                "id": m.id,
                "sender_id": m.sender_id,
                "is_mine": m.sender_id == current_user.id,
                "body": m.body,
                "is_read": m.is_read,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.post("/messages/conversations/{conv_id}/send", status_code=status.HTTP_201_CREATED)
def send_message(
    conv_id: int,
    payload: MessageSendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = db.get(Conversation, conv_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if current_user.id not in (conv.buyer_id, conv.farmer_user_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a participant.")

    now = datetime.now(timezone.utc)
    msg = Message(conversation_id=conv.id, sender_id=current_user.id, body=payload.body.strip())
    db.add(msg)
    conv.last_message_at = now

    recipient_id = conv.farmer_user_id if current_user.id == conv.buyer_id else conv.buyer_id
    NotificationService.notify(
        db,
        user_id=recipient_id,
        notif_type="new_message",
        title=f"Message from {current_user.full_name}",
        message=payload.body.strip()[:120],
        link_url="/farmer/messages" if recipient_id == conv.farmer_user_id else "/buyer/messages",
    )
    db.commit()
    db.refresh(msg)
    return {"id": msg.id, "body": msg.body, "created_at": msg.created_at.isoformat()}


# --- NOTIFICATIONS ---
@router.get("/notifications")
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notifs = db.scalars(
        select(Notification).where(Notification.user_id == current_user.id).order_by(Notification.created_at.desc()).limit(50)
    ).all()
    unread = sum(1 for n in notifs if not n.is_read)
    return {
        "unread_count": unread,
        "items": [
            {
                "id": n.id,
                "type": n.type,
                "title": n.title,
                "message": n.message,
                "link_url": n.link_url,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in notifs
        ],
    }


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, notif_id)
    if not notif or notif.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"ok": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notifs = db.scalars(
        select(Notification).where(Notification.user_id == current_user.id, Notification.is_read == False)
    ).all()
    for n in notifs:
        n.is_read = True
    db.commit()
    return {"marked_read": len(notifs)}


@router.get("/notifications/preferences")
def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = NotificationService.ensure_preferences(db, current_user.id)
    db.commit()
    return {
        "order_updates": pref.order_updates,
        "messages": pref.messages,
        "verification_and_account": pref.verification_and_account,
        "ai_and_demand": pref.ai_and_demand,
        "email_enabled": pref.email_enabled,
        "sms_enabled": pref.sms_enabled,
        "push_enabled": pref.push_enabled,
    }


@router.patch("/notifications/preferences")
def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = NotificationService.ensure_preferences(db, current_user.id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(pref, k, v)
    db.commit()
    return {"message": "Notification preferences saved."}


# --- SUPPORT TICKETS & DISPUTES ---
@router.get("/support/tickets")
def list_my_support_tickets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(SupportTicket).order_by(SupportTicket.created_at.desc())
    if current_user.role != "admin":
        stmt = stmt.where(SupportTicket.user_id == current_user.id)
    tickets = db.scalars(stmt).all()
    return [
        {
            "id": t.id,
            "ticket_number": t.ticket_number,
            "category": t.category,
            "order_id": t.order_id,
            "subject": t.subject,
            "description": t.description,
            "has_evidence": bool(t.evidence_file_key),
            "status": t.status,
            "admin_response": t.admin_response,
            "resolution_notes": t.resolution_notes,
            "created_at": t.created_at.isoformat(),
        }
        for t in tickets
    ]


@router.post("/support/tickets", status_code=status.HTTP_201_CREATED)
async def create_support_ticket(
    category: str = Form(...),
    subject: str = Form(...),
    description: str = Form(...),
    order_id: Optional[int] = Form(default=None),
    evidence: Optional[UploadFile] = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evidence_key = None
    if evidence is not None and evidence.filename:
        stored = await save_validated_upload(evidence, scope="private", folder=f"support/{current_user.id}", allow_pdf=True)
        evidence_key = stored.storage_key

    ticket = SupportTicket(
        ticket_number=f"CC-TKT-{uuid.uuid4().hex[:7].upper()}",
        user_id=current_user.id,
        order_id=order_id,
        category=category.strip(),
        subject=subject.strip(),
        description=description.strip(),
        evidence_file_key=evidence_key,
        status="open",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return {"id": ticket.id, "ticket_number": ticket.ticket_number, "status": ticket.status}


@router.get("/disputes")
def list_my_disputes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Dispute).order_by(Dispute.created_at.desc())
    if current_user.role != "admin":
        stmt = stmt.where(or_(Dispute.raised_by == current_user.id, Dispute.against_user_id == current_user.id))
    disputes = db.scalars(stmt).all()
    return [
        {
            "id": d.id,
            "dispute_number": d.dispute_number,
            "order_id": d.order_id,
            "reason": d.reason,
            "description": d.description,
            "has_evidence": bool(d.evidence_file_key),
            "status": d.status,
            "refund_eligible": d.refund_eligible,
            "recommended_refund_amount": float(d.recommended_refund_amount) if d.recommended_refund_amount else None,
            "admin_notes": d.admin_notes,
            "created_at": d.created_at.isoformat(),
        }
        for d in disputes
    ]


@router.post("/disputes", status_code=status.HTTP_201_CREATED)
async def create_dispute(
    order_id: int = Form(...),
    reason: str = Form(...),
    description: str = Form(...),
    evidence: Optional[UploadFile] = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    farmer = db.get(FarmerProfile, order.farmer_id)
    farmer_uid = farmer.user_id if farmer else 0

    if current_user.id == order.buyer_id:
        against_id = farmer_uid
    elif current_user.id == farmer_uid:
        against_id = order.buyer_id
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only order participants may raise a dispute.")

    evidence_key = None
    if evidence is not None and evidence.filename:
        stored = await save_validated_upload(evidence, scope="private", folder=f"disputes/{order.id}", allow_pdf=True)
        evidence_key = stored.storage_key

    dispute = Dispute(
        dispute_number=f"CC-DSP-{uuid.uuid4().hex[:7].upper()}",
        order_id=order.id,
        raised_by=current_user.id,
        against_user_id=against_id,
        reason=reason.strip(),
        description=description.strip(),
        evidence_file_key=evidence_key,
        status="open",
    )
    db.add(dispute)
    order.order_status = "disputed"
    NotificationService.notify(
        db,
        user_id=against_id,
        notif_type="dispute_opened",
        title=f"Dispute opened for {order.order_number}",
        message=f"Dispute {dispute.dispute_number} raised: {reason.strip()}",
        link_url="/buyer/orders" if against_id == order.buyer_id else "/farmer/orders",
    )
    db.commit()
    db.refresh(dispute)
    return {"id": dispute.id, "dispute_number": dispute.dispute_number, "status": dispute.status}
