from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import require_roles
from app.db.session import get_db
from app.models.catalog import Product
from app.models.commerce import CheckoutGroup, Order
from app.models.engagement import QuoteRequest, SavedItem
from app.models.user import BusinessProfile, BuyerProfile, FarmerProfile, User
from app.schemas.buyer import BuyerOnboardingRequest, QuoteRequestCreate
from app.services.notifications import NotificationService

router = APIRouter(prefix="/buyer", tags=["Buyer Portal"])


@router.get("/profile")
def get_buyer_profile(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    bp = db.scalar(select(BuyerProfile).where(BuyerProfile.user_id == current_user.id))
    if not bp:
        bp = BuyerProfile(user_id=current_user.id)
        db.add(bp)
        db.commit()
        db.refresh(bp)

    biz = db.scalar(select(BusinessProfile).where(BusinessProfile.user_id == current_user.id))
    return {
        "user_id": current_user.id,
        "full_name": current_user.full_name,
        "phone": current_user.phone,
        "email": current_user.email,
        "buyer_type": current_user.buyer_type or "consumer",
        "buyer_profile": {
            "default_address_line": bp.default_address_line,
            "village_or_area": bp.village_or_area,
            "city": bp.city,
            "district": bp.district,
            "state": bp.state,
            "pincode": bp.pincode,
            "delivery_instructions": bp.delivery_instructions,
            "onboarding_completed": bp.onboarding_completed,
        },
        "business_profile": (
            {
                "id": biz.id,
                "business_name": biz.business_name,
                "business_type": biz.business_type,
                "gstin_optional": biz.gstin_optional,
                "contact_person": biz.contact_person,
                "business_phone": biz.business_phone,
                "business_email": biz.business_email,
                "delivery_address": biz.delivery_address,
                "city": biz.city,
                "district": biz.district,
                "state": biz.state,
                "pincode": biz.pincode,
                "typical_monthly_volume": biz.typical_monthly_volume,
                "verified_business": biz.verified_business,
            }
            if biz
            else None
        ),
    }


@router.put("/onboarding")
def complete_buyer_onboarding(
    payload: BuyerOnboardingRequest,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    current_user.buyer_type = payload.buyer_type
    bp = db.scalar(select(BuyerProfile).where(BuyerProfile.user_id == current_user.id))
    if not bp:
        bp = BuyerProfile(user_id=current_user.id)
        db.add(bp)

    bp.default_address_line = payload.default_address_line.strip()
    bp.village_or_area = payload.village_or_area.strip()
    bp.city = payload.city.strip()
    bp.district = payload.district.strip()
    bp.state = payload.state.strip()
    bp.pincode = payload.pincode.strip()
    bp.delivery_instructions = payload.delivery_instructions
    bp.onboarding_completed = True

    if payload.buyer_type == "business":
        if not payload.business_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Business name is required for business buyer profiles.",
            )
        biz = db.scalar(select(BusinessProfile).where(BusinessProfile.user_id == current_user.id))
        if not biz:
            biz = BusinessProfile(user_id=current_user.id, business_name=payload.business_name.strip())
            db.add(biz)
        biz.business_name = payload.business_name.strip()
        biz.business_type = payload.business_type or "restaurant"
        biz.gstin_optional = payload.gstin_optional
        biz.contact_person = payload.contact_person or current_user.full_name
        biz.business_phone = payload.business_phone or current_user.phone
        biz.business_email = payload.business_email or current_user.email
        biz.delivery_address = payload.default_address_line.strip()
        biz.city = payload.city.strip()
        biz.district = payload.district.strip()
        biz.state = payload.state.strip()
        biz.pincode = payload.pincode.strip()
        biz.typical_monthly_volume = payload.typical_monthly_volume

    db.commit()
    return {"message": "Buyer profile updated.", "buyer_type": current_user.buyer_type, "onboarding_completed": True}


@router.get("/dashboard")
def get_buyer_dashboard(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    orders = db.scalars(
        select(Order).where(Order.buyer_id == current_user.id).order_by(Order.created_at.desc())
    ).all()
    groups = db.scalars(
        select(CheckoutGroup).where(CheckoutGroup.buyer_id == current_user.id).order_by(CheckoutGroup.created_at.desc())
    ).all()
    saved_count = len(db.scalars(select(SavedItem).where(SavedItem.user_id == current_user.id)).all())

    active_orders = [
        o for o in orders if o.order_status in ("pending_acceptance", "accepted", "processing", "ready_for_pickup", "out_for_delivery")
    ]
    total_spent = sum((Decimal(o.total_amount) for o in orders if o.payment_status == "paid"), Decimal("0.00"))

    return {
        "buyer_type": current_user.buyer_type or "consumer",
        "total_orders": len(orders),
        "active_orders_count": len(active_orders),
        "checkout_groups_count": len(groups),
        "saved_items_count": saved_count,
        "total_spent_inr": float(total_spent),
        "recent_orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "order_status": o.order_status,
                "payment_status": o.payment_status,
                "total_amount": float(o.total_amount),
                "fulfilment_method": o.fulfilment_method,
                "created_at": o.created_at.isoformat(),
            }
            for o in orders[:5]
        ],
    }


@router.get("/saved")
def list_saved_items(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    saved = db.scalars(select(SavedItem).where(SavedItem.user_id == current_user.id)).all()
    products = []
    farmers = []
    for item in saved:
        if item.product_id:
            p = db.scalar(
                select(Product)
                .options(joinedload(Product.inventory), joinedload(Product.images), joinedload(Product.farmer).joinedload(FarmerProfile.user))
                .where(Product.id == item.product_id)
            )
            if p:
                primary_img = next((img.image_url for img in p.images if img.is_primary), None) or (p.images[0].image_url if p.images else None)
                products.append(
                    {
                        "saved_id": item.id,
                        "product_id": p.id,
                        "name": p.name,
                        "price_per_unit": float(p.price_per_unit),
                        "unit": p.unit,
                        "district": p.district,
                        "state": p.state,
                        "farmer_name": p.farmer.user.full_name if p.farmer and p.farmer.user else "Farmer",
                        "available_quantity": float(p.inventory.available_quantity) if p.inventory else 0,
                        "image_url": primary_img,
                    }
                )
        elif item.farmer_id:
            f = db.scalar(
                select(FarmerProfile).options(joinedload(FarmerProfile.user), joinedload(FarmerProfile.farms)).where(FarmerProfile.id == item.farmer_id)
            )
            if f:
                farmers.append(
                    {
                        "saved_id": item.id,
                        "farmer_id": f.id,
                        "farmer_name": f.user.full_name if f.user else "Farmer",
                        "farm_name": f.farms[0].farm_name if f.farms else "",
                        "district": f.district,
                        "state": f.state,
                        "verification_status": f.verification_status,
                        "rating_avg": float(f.rating_avg),
                    }
                )
    return {"products": products, "farmers": farmers}


@router.post("/saved/product/{product_id}")
def toggle_saved_product(
    product_id: int,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(SavedItem).where(SavedItem.user_id == current_user.id, SavedItem.product_id == product_id)
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"saved": False}
    if not db.get(Product, product_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    db.add(SavedItem(user_id=current_user.id, product_id=product_id))
    db.commit()
    return {"saved": True}


@router.post("/saved/farmer/{farmer_id}")
def toggle_saved_farmer(
    farmer_id: int,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(SavedItem).where(SavedItem.user_id == current_user.id, SavedItem.farmer_id == farmer_id)
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"saved": False}
    if not db.get(FarmerProfile, farmer_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farmer not found.")
    db.add(SavedItem(user_id=current_user.id, farmer_id=farmer_id))
    db.commit()
    return {"saved": True}


@router.get("/quotes")
def list_buyer_quotes(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    quotes = db.scalars(
        select(QuoteRequest).where(QuoteRequest.business_buyer_id == current_user.id).order_by(QuoteRequest.created_at.desc())
    ).all()
    out = []
    for q in quotes:
        prod = db.get(Product, q.product_id)
        fp = db.scalar(select(FarmerProfile).options(joinedload(FarmerProfile.user)).where(FarmerProfile.id == q.farmer_id))
        out.append(
            {
                "id": q.id,
                "product_id": q.product_id,
                "product_name": prod.name if prod else "Product",
                "unit": prod.unit if prod else "kg",
                "farmer_name": fp.user.full_name if fp and fp.user else "Farmer",
                "requested_qty": float(q.requested_qty),
                "target_price": float(q.target_price) if q.target_price else None,
                "delivery_pincode": q.delivery_pincode,
                "notes": q.notes,
                "status": q.status,
                "farmer_quoted_price": float(q.farmer_quoted_price) if q.farmer_quoted_price else None,
                "farmer_notes": q.farmer_notes,
                "created_at": q.created_at.isoformat(),
            }
        )
    return out


@router.post("/quotes", status_code=status.HTTP_201_CREATED)
def create_quote_request(
    payload: QuoteRequestCreate,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    if current_user.buyer_type != "business":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Quote requests are available for Business Buyer accounts.",
        )
    product = db.scalar(
        select(Product).options(joinedload(Product.farmer)).where(Product.id == payload.product_id)
    )
    if not product or product.listing_status != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active product not found.")

    qr = QuoteRequest(
        business_buyer_id=current_user.id,
        farmer_id=product.farmer_id,
        product_id=product.id,
        requested_qty=payload.requested_qty,
        target_price=payload.target_price,
        delivery_pincode=payload.delivery_pincode,
        notes=payload.notes,
    )
    db.add(qr)
    db.flush()

    NotificationService.notify(
        db,
        user_id=product.farmer.user_id,
        notif_type="quote_requested",
        title=f"Bulk quote request for {product.name}",
        message=f"A business buyer requested {payload.requested_qty} {product.unit} to PIN {payload.delivery_pincode}.",
        link_url="/farmer/orders",
    )
    db.commit()
    return {"id": qr.id, "status": qr.status, "message": "Quote request sent to farmer."}
