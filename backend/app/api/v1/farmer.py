import re
import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit_log
from app.core.deps import require_roles
from app.core.security import get_client_ip
from app.db.session import get_db
from app.models.ai import QualityAssessment
from app.models.catalog import Category, Product, ProductImage, ProductInventory
from app.models.commerce import Order, OrderItem
from app.models.engagement import Conversation, Message, Notification, QuoteRequest
from app.models.finance import FarmerPayout
from app.models.system import PlatformSetting
from app.models.user import Farm, FarmerProfile, User, VerificationDocument
from app.schemas.buyer import QuoteRespondRequest
from app.schemas.farmer import FarmOut, FarmPayload, FarmerOnboardingRequest, FarmerProfileOut, VerificationDocOut
from app.schemas.product import ProductCreateRequest, ProductOut, ProductUpdateRequest, StockAdjustmentRequest
from app.services.notifications import NotificationService
from app.services.storage import save_validated_upload

router = APIRouter(prefix="/farmer", tags=["Farmer Portal"])


def _get_or_create_farmer(db: Session, user: User) -> FarmerProfile:
    fp = db.scalar(
        select(FarmerProfile)
        .options(joinedload(FarmerProfile.farms), joinedload(FarmerProfile.verification_documents))
        .where(FarmerProfile.user_id == user.id)
    )
    if not fp:
        fp = FarmerProfile(user_id=user.id, verification_status="not_submitted")
        db.add(fp)
        db.flush()
    return fp


def serialize_product(p: Product) -> ProductOut:
    farmer = p.farmer
    farmer_user = farmer.user if farmer else None
    farm = p.farm
    inv = p.inventory
    cat = p.category
    eff_grade = p.farmer_confirmed_grade or p.ai_grade
    return ProductOut(
        id=p.id,
        farmer_id=p.farmer_id,
        farmer_user_id=farmer.user_id if farmer else 0,
        farmer_name=farmer_user.full_name if farmer_user else "Farmer",
        farmer_verified=bool(farmer and farmer.verification_status == "verified"),
        farmer_rating_avg=farmer.rating_avg if farmer else Decimal("0.00"),
        farmer_rating_count=farmer.rating_count if farmer else 0,
        farm_id=p.farm_id,
        farm_name=farm.farm_name if farm else "",
        category_id=p.category_id,
        category_name=cat.name if cat else "",
        name=p.name,
        slug=p.slug,
        variety=p.variety,
        description=p.description,
        price_per_unit=p.price_per_unit,
        unit=p.unit,
        min_order_qty=p.min_order_qty,
        max_order_qty=p.max_order_qty,
        available_quantity=inv.available_quantity if inv else Decimal("0.000"),
        reserved_quantity=inv.reserved_quantity if inv else Decimal("0.000"),
        low_stock_threshold=inv.low_stock_threshold if inv else Decimal("10.000"),
        harvest_date=p.harvest_date,
        available_from=p.available_from,
        location_label=p.location_label,
        district=p.district,
        state=p.state,
        pincode=p.pincode,
        delivery_available=p.delivery_available,
        pickup_available=p.pickup_available,
        delivery_fee=farm.delivery_fee if farm else Decimal("0.00"),
        serviceable_pincodes=list(farm.serviceable_pincodes or []) if farm else [],
        is_bulk_available=p.is_bulk_available,
        bulk_min_qty=p.bulk_min_qty,
        bulk_price_per_unit=p.bulk_price_per_unit,
        certification_claimed=p.certification_claimed,
        certification_verified=p.certification_verified,
        ai_grade=p.ai_grade,
        farmer_confirmed_grade=p.farmer_confirmed_grade,
        effective_grade=eff_grade,
        listing_status=p.listing_status,
        moderation_notes=p.moderation_notes,
        views_count=p.views_count,
        order_count=p.order_count,
        images=[
            {
                "id": img.id,
                "image_url": img.image_url,
                "alt_text": img.alt_text,
                "is_primary": img.is_primary,
                "sort_order": img.sort_order,
            }
            for img in p.images
        ],
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get("/profile", response_model=FarmerProfileOut)
def get_farmer_profile(
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    db.commit()
    db.refresh(fp)
    return fp


@router.put("/onboarding", response_model=FarmerProfileOut)
def complete_farmer_onboarding(
    payload: FarmerOnboardingRequest,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    current_user.full_name = payload.full_name.strip()
    if payload.email:
        current_user.email = payload.email.strip().lower()

    fp.village = payload.village.strip()
    fp.district = payload.district.strip()
    fp.state = payload.state.strip()
    fp.pincode = payload.pincode.strip()
    fp.bio = payload.bio
    fp.products_cultivated = payload.products_cultivated
    fp.years_experience = payload.years_experience
    fp.onboarding_completed = True

    farm = fp.farms[0] if fp.farms else Farm(farmer_id=fp.id, farm_name=payload.farm.farm_name)
    if not fp.farms:
        db.add(farm)
    farm.farm_name = payload.farm.farm_name.strip()
    farm.village = payload.farm.village.strip()
    farm.district = payload.farm.district.strip()
    farm.state = payload.farm.state.strip()
    farm.pincode = payload.farm.pincode.strip()
    farm.size_acres = payload.farm.size_acres
    farm.irrigation_type = payload.farm.irrigation_type
    farm.primary_crops = payload.farm.primary_crops
    farm.description = payload.farm.description
    farm.delivery_available = payload.farm.delivery_available
    farm.pickup_available = payload.farm.pickup_available
    farm.serviceable_pincodes = payload.farm.serviceable_pincodes or [payload.farm.pincode]
    farm.delivery_radius_km = payload.farm.delivery_radius_km
    farm.delivery_fee = payload.farm.delivery_fee
    farm.min_order_value = payload.farm.min_order_value
    farm.prep_time_hours = payload.farm.prep_time_hours

    db.commit()
    db.refresh(fp)
    return fp


@router.post("/farms", response_model=FarmOut, status_code=status.HTTP_201_CREATED)
def add_farm(
    payload: FarmPayload,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    farm = Farm(
        farmer_id=fp.id,
        farm_name=payload.farm_name.strip(),
        village=payload.village.strip(),
        district=payload.district.strip(),
        state=payload.state.strip(),
        pincode=payload.pincode.strip(),
        size_acres=payload.size_acres,
        irrigation_type=payload.irrigation_type,
        primary_crops=payload.primary_crops,
        description=payload.description,
        delivery_available=payload.delivery_available,
        pickup_available=payload.pickup_available,
        serviceable_pincodes=payload.serviceable_pincodes or [payload.pincode],
        delivery_radius_km=payload.delivery_radius_km,
        delivery_fee=payload.delivery_fee,
        min_order_value=payload.min_order_value,
        prep_time_hours=payload.prep_time_hours,
    )
    db.add(farm)
    db.commit()
    db.refresh(farm)
    return farm


@router.patch("/farms/{farm_id}", response_model=FarmOut)
def update_farm(
    farm_id: int,
    payload: FarmPayload,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    farm = db.get(Farm, farm_id)
    if not farm or farm.farmer_id != fp.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found.")

    for field, val in payload.model_dump().items():
        setattr(farm, field, val)
    db.commit()
    db.refresh(farm)
    return farm


@router.post("/verification/documents", response_model=VerificationDocOut, status_code=status.HTTP_201_CREATED)
async def upload_verification_document(
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    allowed_types = {"land_record", "farmer_id_card", "fpo_certificate", "organic_certificate", "farm_photo", "other"}
    if doc_type not in allowed_types:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported document type.")

    fp = _get_or_create_farmer(db, current_user)
    stored = await save_validated_upload(file, scope="private", folder=f"verification/{fp.id}", allow_pdf=True)

    doc = VerificationDocument(
        farmer_id=fp.id,
        doc_type=doc_type,
        file_key=stored.storage_key,
        original_filename=stored.original_filename,
        mime_type=stored.mime_type,
        file_size=stored.file_size,
        status="pending",
    )
    db.add(doc)
    if fp.verification_status in ("not_submitted", "rejected"):
        fp.verification_status = "pending"

    db.commit()
    db.refresh(doc)
    return doc


@router.post("/verification/submit", response_model=FarmerProfileOut)
def submit_for_verification(
    request: Request,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    if not fp.onboarding_completed or not fp.farms:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please complete your farmer profile and farm details before submitting verification.",
        )
    if fp.verification_status == "suspended":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Suspended accounts cannot submit verification.")
    if fp.verification_status != "verified":
        fp.verification_status = "pending"

    NotificationService.notify(
        db,
        user_id=current_user.id,
        notif_type="verification_submitted",
        title="Verification submitted",
        message="Your farm verification application is pending administrator review.",
        link_url="/farmer/verification",
    )
    record_audit_log(
        db,
        actor=current_user,
        action="farmer_verification_submitted",
        entity_type="farmer_profile",
        entity_id=fp.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(fp)
    return fp


@router.get("/dashboard")
def get_farmer_dashboard(
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    products = db.scalars(
        select(Product).options(joinedload(Product.inventory)).where(Product.farmer_id == fp.id)
    ).all()
    orders = db.scalars(
        select(Order)
        .options(joinedload(Order.items))
        .where(Order.farmer_id == fp.id)
        .order_by(Order.created_at.desc())
    ).unique().all()

    pending_acceptance = [o for o in orders if o.order_status == "pending_acceptance"]
    in_progress = [
        o for o in orders if o.order_status in ("accepted", "processing", "ready_for_pickup", "out_for_delivery")
    ]
    pending_orders = [o for o in orders if o.order_status in ("pending_acceptance", "accepted", "processing")]
    delivered_orders = [o for o in orders if o.order_status in ("delivered", "completed")]
    total_net_earnings = sum((Decimal(o.farmer_net_amount) for o in delivered_orders), Decimal("0.00"))

    payouts = db.scalars(select(FarmerPayout).where(FarmerPayout.farmer_id == fp.id)).all()
    pending_payout = sum(
        (Decimal(p.net_amount) for p in payouts if p.status in ("pending", "scheduled")),
        Decimal("0.00"),
    )

    low_stock = [
        {
            "product_id": p.id,
            "name": p.name,
            "available": float(p.inventory.available_quantity) if p.inventory else 0,
            "unit": p.unit,
        }
        for p in products
        if p.inventory and p.inventory.available_quantity <= p.inventory.low_stock_threshold
    ]
    sold_out_count = sum(
        1 for p in products if p.listing_status == "sold_out" or (p.inventory and p.inventory.available_quantity <= 0)
    )
    in_stock_count = max(0, len(products) - len(low_stock))

    # Aggregate real revenue & quantity per product from non-cancelled/rejected orders
    prod_perf: dict[str, dict] = {}
    for o in orders:
        if o.order_status in ("cancelled", "rejected"):
            continue
        for item in o.items:
            key = item.product_name_snapshot
            if key not in prod_perf:
                prod_perf[key] = {"name": key, "revenue": 0.0, "orders": 0, "quantity": 0.0, "unit": item.unit_snapshot}
            prod_perf[key]["revenue"] = round(prod_perf[key]["revenue"] + float(item.line_total), 2)
            prod_perf[key]["orders"] += 1
            prod_perf[key]["quantity"] = round(prod_perf[key]["quantity"] + float(item.quantity), 2)

    sales_chart = sorted(prod_perf.values(), key=lambda x: x["revenue"], reverse=True)[:6]

    unread_notifs = db.scalar(
        select(func.count()).select_from(Notification).where(
            Notification.user_id == current_user.id,
            Notification.is_read == False,
        )
    ) or 0

    unread_messages = db.scalar(
        select(func.count())
        .select_from(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(
            Conversation.farmer_user_id == current_user.id,
            Message.sender_id != current_user.id,
            Message.is_read == False,
        )
    ) or 0

    open_quotes = db.scalar(
        select(func.count()).select_from(QuoteRequest).where(
            QuoteRequest.farmer_id == fp.id,
            QuoteRequest.status == "pending",
        )
    ) or 0

    primary_farm = fp.farms[0] if fp.farms else None
    actionable = pending_acceptance + in_progress

    return {
        "verification_status": fp.verification_status,
        "onboarding_completed": fp.onboarding_completed,
        "has_documents": len(fp.verification_documents) > 0,
        "farm_name": primary_farm.farm_name if primary_farm else None,
        "location_label": f"{fp.village}, {fp.district}, {fp.state}".strip(", ") if fp.district else "",
        "pincode": fp.pincode,
        "farm_count": len(fp.farms),
        "total_products": len(products),
        "active_products": sum(1 for p in products if p.listing_status == "active"),
        "pending_moderation_products": sum(1 for p in products if p.listing_status == "pending_moderation"),
        "pending_orders_count": len(pending_orders),
        "pending_acceptance_count": len(pending_acceptance),
        "in_progress_orders_count": len(in_progress),
        "total_orders_count": len(orders),
        "completed_orders_count": len(delivered_orders),
        "total_net_earnings": float(total_net_earnings),
        "pending_payout_amount": float(pending_payout),
        "rating_avg": float(fp.rating_avg),
        "rating_count": fp.rating_count,
        "low_stock_alerts": low_stock,
        "inventory_summary": {
            "healthy": in_stock_count,
            "low_stock": len(low_stock),
            "sold_out": sold_out_count,
        },
        "unread_notifications": unread_notifs,
        "unread_messages": unread_messages,
        "open_quotes_count": open_quotes,
        "product_sales_chart": sales_chart,
        "actionable_orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "order_status": o.order_status,
                "payment_status": o.payment_status,
                "total_amount": float(o.total_amount),
                "farmer_net_amount": float(o.farmer_net_amount),
                "fulfilment_method": o.fulfilment_method,
                "items_summary": ", ".join(f"{it.product_name_snapshot} ({float(it.quantity):g} {it.unit_snapshot})" for it in o.items[:3]),
                "created_at": o.created_at.isoformat(),
            }
            for o in actionable[:6]
        ],
        "recent_orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "order_status": o.order_status,
                "payment_status": o.payment_status,
                "total_amount": float(o.total_amount),
                "farmer_net_amount": float(o.farmer_net_amount),
                "fulfilment_method": o.fulfilment_method,
                "items_summary": ", ".join(f"{it.product_name_snapshot} ({float(it.quantity):g} {it.unit_snapshot})" for it in o.items[:3]),
                "created_at": o.created_at.isoformat(),
            }
            for o in orders[:5]
        ],
    }


@router.get("/products", response_model=List[ProductOut])
def list_my_products(
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    products = db.scalars(
        select(Product)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.images),
            joinedload(Product.category),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .where(Product.farmer_id == fp.id)
        .order_by(Product.created_at.desc())
    ).unique().all()
    return [serialize_product(p) for p in products]


@router.post("/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreateRequest,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    farm = db.get(Farm, payload.farm_id)
    if not farm or farm.farmer_id != fp.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected farm not found.")

    category = db.get(Category, payload.category_id)
    if not category or not category.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    if payload.is_bulk_available and payload.bulk_price_per_unit is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Bulk price is required when bulk ordering is enabled.")

    slug_base = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-")
    slug = f"{slug_base}-{uuid.uuid4().hex[:6]}"

    mod_setting = db.scalar(select(PlatformSetting).where(PlatformSetting.key == "moderation_config"))
    require_mod_all = bool(mod_setting and mod_setting.value_json.get("require_all_product_approval", False))

    if not payload.submit_for_listing:
        status_val = "draft"
    elif payload.available_quantity <= 0:
        status_val = "sold_out"
    elif fp.verification_status == "verified" and not require_mod_all:
        status_val = "active"
    else:
        status_val = "pending_moderation"

    product = Product(
        farmer_id=fp.id,
        farm_id=farm.id,
        category_id=category.id,
        name=payload.name.strip(),
        slug=slug,
        variety=payload.variety.strip() if payload.variety else None,
        description=payload.description.strip(),
        price_per_unit=payload.price_per_unit,
        unit=payload.unit,
        min_order_qty=payload.min_order_qty,
        max_order_qty=payload.max_order_qty,
        harvest_date=payload.harvest_date,
        available_from=payload.available_from,
        location_label=f"{farm.village}, {farm.district}".strip(", "),
        district=farm.district,
        state=farm.state,
        pincode=farm.pincode,
        delivery_available=payload.delivery_available and farm.delivery_available,
        pickup_available=payload.pickup_available and farm.pickup_available,
        is_bulk_available=payload.is_bulk_available,
        bulk_min_qty=payload.bulk_min_qty,
        bulk_price_per_unit=payload.bulk_price_per_unit,
        certification_claimed=payload.certification_claimed,
        certification_verified=False,  # Requires admin document review; never trusted blindly
        ai_grade=payload.ai_grade,
        farmer_confirmed_grade=payload.farmer_confirmed_grade or payload.ai_grade,
        listing_status=status_val,
    )
    db.add(product)
    db.flush()

    db.add(
        ProductInventory(
            product_id=product.id,
            available_quantity=payload.available_quantity,
            reserved_quantity=Decimal("0.000"),
            low_stock_threshold=payload.low_stock_threshold,
        )
    )

    for idx, url in enumerate(payload.image_urls):
        db.add(
            ProductImage(
                product_id=product.id,
                image_url=url,
                alt_text=f"{product.name} photo {idx + 1}",
                is_primary=(idx == 0),
                sort_order=idx,
            )
        )

    if payload.quality_assessment_id:
        qa = db.get(QualityAssessment, payload.quality_assessment_id)
        if qa and qa.farmer_id == fp.id:
            qa.product_id = product.id
            if payload.farmer_confirmed_grade:
                qa.farmer_confirmed_grade = payload.farmer_confirmed_grade

    db.commit()
    loaded = db.scalar(
        select(Product)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.images),
            joinedload(Product.category),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .where(Product.id == product.id)
    )
    return serialize_product(loaded)


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    payload: ProductUpdateRequest,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    product = db.scalar(
        select(Product)
        .options(joinedload(Product.inventory), joinedload(Product.images), joinedload(Product.category), joinedload(Product.farm), joinedload(Product.farmer).joinedload(FarmerProfile.user))
        .where(Product.id == product_id, Product.farmer_id == fp.id)
    )
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    data = payload.model_dump(exclude_unset=True)
    if "available_quantity" in data and product.inventory:
        product.inventory.available_quantity = data.pop("available_quantity")
    if "low_stock_threshold" in data and product.inventory:
        product.inventory.low_stock_threshold = data.pop("low_stock_threshold")
    if "image_urls" in data:
        urls = data.pop("image_urls")
        for old in list(product.images):
            db.delete(old)
        db.flush()
        for idx, url in enumerate(urls or []):
            db.add(
                ProductImage(
                    product_id=product.id,
                    image_url=url,
                    alt_text=f"{product.name} photo {idx + 1}",
                    is_primary=(idx == 0),
                    sort_order=idx,
                )
            )
    if "listing_status" in data:
        requested = data.pop("listing_status")
        if requested == "active" and fp.verification_status != "verified":
            product.listing_status = "pending_moderation"
        else:
            product.listing_status = requested

    for key, val in data.items():
        setattr(product, key, val)

    if product.inventory and product.inventory.available_quantity <= 0 and product.listing_status == "active":
        product.listing_status = "sold_out"

    db.commit()
    db.refresh(product)
    return serialize_product(product)


@router.patch("/products/{product_id}/stock", response_model=ProductOut)
def adjust_product_stock(
    product_id: int,
    payload: StockAdjustmentRequest,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    product = db.scalar(
        select(Product)
        .options(joinedload(Product.inventory), joinedload(Product.images), joinedload(Product.category), joinedload(Product.farm), joinedload(Product.farmer).joinedload(FarmerProfile.user))
        .where(Product.id == product_id, Product.farmer_id == fp.id)
    )
    if not product or not product.inventory:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    product.inventory.available_quantity = payload.available_quantity
    if payload.low_stock_threshold is not None:
        product.inventory.low_stock_threshold = payload.low_stock_threshold

    if payload.available_quantity <= 0 and product.listing_status == "active":
        product.listing_status = "sold_out"
    elif payload.available_quantity > 0 and product.listing_status == "sold_out":
        product.listing_status = "active"

    db.commit()
    db.refresh(product)
    return serialize_product(product)


@router.delete("/products/{product_id}")
def delete_or_deactivate_product(
    product_id: int,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    product = db.scalar(select(Product).where(Product.id == product_id, Product.farmer_id == fp.id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    has_orders = db.scalar(select(OrderItem).where(OrderItem.product_id == product.id))
    if has_orders:
        product.listing_status = "inactive"
        db.commit()
        return {"message": "Product has existing order history and was deactivated to preserve transaction records."}

    db.delete(product)
    db.commit()
    return {"message": "Product deleted."}


@router.get("/earnings")
def get_farmer_earnings(
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    orders = db.scalars(
        select(Order).where(Order.farmer_id == fp.id).order_by(Order.created_at.desc())
    ).all()
    payouts = db.scalars(
        select(FarmerPayout).where(FarmerPayout.farmer_id == fp.id).order_by(FarmerPayout.created_at.desc())
    ).all()

    gross_total = sum(
        (Decimal(o.subtotal) + Decimal(o.delivery_fee) for o in orders if o.order_status not in ("cancelled", "rejected")),
        Decimal("0.00"),
    )
    commission_total = sum(
        (Decimal(o.commission_amount) for o in orders if o.order_status not in ("cancelled", "rejected")),
        Decimal("0.00"),
    )
    net_total = sum(
        (Decimal(o.farmer_net_amount) for o in orders if o.order_status in ("delivered", "completed")),
        Decimal("0.00"),
    )
    pending_payout_total = sum(
        (Decimal(p.net_amount) for p in payouts if p.status in ("pending", "scheduled")),
        Decimal("0.00"),
    )
    demo_settled_total = sum(
        (Decimal(p.net_amount) for p in payouts if p.status == "demo_settled"),
        Decimal("0.00"),
    )

    return {
        "gross_sales": float(gross_total),
        "commission_deducted": float(commission_total),
        "net_earned_completed": float(net_total),
        "pending_payout_total": float(pending_payout_total),
        "demo_settled_total": float(demo_settled_total),
        "payout_notice": "Payout statuses marked 'demo_settled' or 'pending' are simulated ledger records until a live bank payout provider is configured.",
        "payouts": [
            {
                "id": p.id,
                "order_id": p.order_id,
                "gross_amount": float(p.gross_amount),
                "commission_deducted": float(p.commission_deducted),
                "net_amount": float(p.net_amount),
                "status": p.status,
                "is_simulated": p.is_simulated,
                "reference_code": p.reference_code,
                "notes": p.notes,
                "settled_at": p.settled_at.isoformat() if p.settled_at else None,
                "created_at": p.created_at.isoformat(),
            }
            for p in payouts
        ],
    }


@router.get("/quotes")
def list_farmer_quotes(
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    quotes = db.scalars(
        select(QuoteRequest).where(QuoteRequest.farmer_id == fp.id).order_by(QuoteRequest.created_at.desc())
    ).all()
    out = []
    for q in quotes:
        prod = db.get(Product, q.product_id)
        buyer = db.get(User, q.business_buyer_id)
        out.append(
            {
                "id": q.id,
                "product_id": q.product_id,
                "product_name": prod.name if prod else "Product",
                "unit": prod.unit if prod else "kg",
                "buyer_name": buyer.full_name if buyer else "Business Buyer",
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


@router.patch("/quotes/{quote_id}")
def respond_to_quote(
    quote_id: int,
    payload: QuoteRespondRequest,
    current_user: User = Depends(require_roles("farmer")),
    db: Session = Depends(get_db),
):
    fp = _get_or_create_farmer(db, current_user)
    q = db.get(QuoteRequest, quote_id)
    if not q or q.farmer_id != fp.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quote request not found.")
    q.status = payload.status
    if payload.farmer_quoted_price is not None:
        q.farmer_quoted_price = payload.farmer_quoted_price
    if payload.farmer_notes is not None:
        q.farmer_notes = payload.farmer_notes

    NotificationService.notify(
        db,
        user_id=q.business_buyer_id,
        notif_type="quote_updated",
        title="Quote request updated",
        message=f"Farmer updated your quote request #{q.id} to '{q.status}'.",
        link_url="/buyer/business",
    )
    db.commit()
    return {"message": "Quote updated.", "status": q.status}
