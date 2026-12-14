from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.v1.farmer import serialize_product
from app.db.session import get_db
from app.models.catalog import Category, Product, ProductInventory
from app.models.engagement import Review
from app.models.user import Farm, FarmerProfile, User
from app.schemas.product import CategoryOut, ProductOut
from app.services.inventory import release_expired_reservations
from app.services.logistics import check_farm_serviceability

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).where(Category.is_active == True).order_by(Category.sort_order)).all()


@router.get("/products")
def search_marketplace_products(
    q: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    grade: Optional[str] = Query(default=None),
    unit: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    pincode: Optional[str] = Query(default=None),
    min_price: Optional[Decimal] = Query(default=None),
    max_price: Optional[Decimal] = Query(default=None),
    in_stock_only: bool = Query(default=True),
    verified_only: bool = Query(default=False),
    bulk_only: bool = Query(default=False),
    sort: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|popular|distance)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=24, ge=1, le=60),
    db: Session = Depends(get_db),
):
    release_expired_reservations(db)
    db.commit()

    stmt = (
        select(Product)
        .join(FarmerProfile, Product.farmer_id == FarmerProfile.id)
        .join(User, FarmerProfile.user_id == User.id)
        .join(ProductInventory, Product.id == ProductInventory.product_id)
        .join(Category, Product.category_id == Category.id)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.images),
            joinedload(Product.category),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .where(Product.listing_status == "active", User.is_active == True, User.is_suspended == False)
    )

    if q:
        term = q.strip().lower()
        stmt = stmt.where(
            or_(
                func.lower(Product.name).contains(term),
                func.lower(func.coalesce(Product.variety, "")).contains(term),
                func.lower(Product.description).contains(term),
                func.lower(Product.district).contains(term),
                func.lower(Product.state).contains(term),
                func.lower(User.full_name).contains(term),
            )
        )

    if category:
        if category.isdigit():
            stmt = stmt.where(Product.category_id == int(category))
        else:
            stmt = stmt.where(Category.slug == category.lower())

    if grade:
        stmt = stmt.where(
            or_(
                Product.farmer_confirmed_grade == grade.upper(),
                (Product.farmer_confirmed_grade.is_(None) & (Product.ai_grade == grade.upper())),
            )
        )
    if unit:
        stmt = stmt.where(Product.unit == unit)
    if state:
        stmt = stmt.where(func.lower(Product.state) == state.strip().lower())
    if district:
        stmt = stmt.where(func.lower(Product.district).contains(district.strip().lower()))
    if min_price is not None:
        stmt = stmt.where(Product.price_per_unit >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price_per_unit <= max_price)
    if in_stock_only:
        stmt = stmt.where(ProductInventory.available_quantity > 0)
    if verified_only:
        stmt = stmt.where(FarmerProfile.verification_status == "verified")
    if bulk_only:
        stmt = stmt.where(Product.is_bulk_available == True)

    products = db.scalars(stmt).unique().all()

    if sort == "price_asc":
        products.sort(key=lambda p: (p.unit, Decimal(p.price_per_unit)))
    elif sort == "price_desc":
        products.sort(key=lambda p: (p.unit, -Decimal(p.price_per_unit)))
    elif sort == "popular":
        products.sort(key=lambda p: (-p.order_count, -p.views_count))
    elif sort == "distance" and pincode:
        pin = pincode.strip()

        def dist_rank(p: Product) -> tuple[int, float]:
            serviceable = [str(x) for x in (p.farm.serviceable_pincodes or [])] if p.farm else []
            if p.pincode == pin:
                return (0, float(p.price_per_unit))
            if pin in serviceable:
                return (1, float(p.price_per_unit))
            if p.pincode[:3] == pin[:3]:
                return (2, float(p.price_per_unit))
            if p.pincode[:2] == pin[:2]:
                return (3, float(p.price_per_unit))
            return (4, float(p.price_per_unit))

        products.sort(key=dist_rank)
    else:
        products.sort(key=lambda p: p.created_at, reverse=True)

    total = len(products)
    start = (page - 1) * page_size
    items = [serialize_product(p) for p in products[start : start + page_size]]
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }


@router.get("/products/compare")
def compare_products(
    ids: Optional[str] = Query(default=None, description="Comma-separated product IDs"),
    q: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """Compare products while grouping strictly by matching unit to avoid invalid price comparisons."""
    stmt = (
        select(Product)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.images),
            joinedload(Product.category),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .where(Product.listing_status == "active")
    )
    if ids:
        id_list = [int(x) for x in ids.split(",") if x.strip().isdigit()]
        if not id_list:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No valid product IDs provided.")
        stmt = stmt.where(Product.id.in_(id_list))
    elif q:
        stmt = stmt.where(func.lower(Product.name).contains(q.strip().lower()))
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide ids or search query q.")

    products = db.scalars(stmt).unique().all()
    serialized = [serialize_product(p) for p in products]

    grouped_by_unit = {}
    for item in serialized:
        grouped_by_unit.setdefault(item.unit, []).append(item)
    for unit_key in grouped_by_unit:
        grouped_by_unit[unit_key].sort(key=lambda x: Decimal(x.price_per_unit))

    return {
        "unit_comparison_notice": "Prices are grouped strictly by matching unit (e.g., kg vs quintal are never compared directly).",
        "groups_by_unit": grouped_by_unit,
    }


@router.get("/products/{product_id}")
def get_product_detail(product_id: int, db: Session = Depends(get_db)):
    release_expired_reservations(db)
    p = db.scalar(
        select(Product)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.images),
            joinedload(Product.category),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .where(Product.id == product_id)
    )
    if not p or p.listing_status in ("draft", "rejected"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    p.views_count += 1
    db.commit()
    db.refresh(p)

    reviews = db.scalars(
        select(Review)
        .where(Review.product_id == p.id, Review.moderation_status == "visible")
        .order_by(Review.created_at.desc())
    ).all()
    review_list = []
    for r in reviews:
        buyer = db.get(User, r.buyer_id)
        review_list.append(
            {
                "id": r.id,
                "rating": r.rating,
                "title": r.title,
                "comment": r.comment,
                "buyer_name": buyer.full_name if buyer else "Verified Buyer",
                "is_verified_purchase": r.is_verified_purchase,
                "created_at": r.created_at.isoformat(),
            }
        )

    related = db.scalars(
        select(Product)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.images),
            joinedload(Product.category),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .where(
            Product.category_id == p.category_id,
            Product.id != p.id,
            Product.listing_status == "active",
        )
        .limit(4)
    ).unique().all()

    return {
        "product": serialize_product(p),
        "farm_details": {
            "id": p.farm.id,
            "farm_name": p.farm.farm_name,
            "village": p.farm.village,
            "district": p.farm.district,
            "state": p.farm.state,
            "pincode": p.farm.pincode,
            "size_acres": float(p.farm.size_acres) if p.farm.size_acres else None,
            "irrigation_type": p.farm.irrigation_type,
            "prep_time_hours": p.farm.prep_time_hours,
            "min_order_value": float(p.farm.min_order_value),
            "delivery_fee": float(p.farm.delivery_fee),
            "serviceable_pincodes": p.farm.serviceable_pincodes or [],
        },
        "reviews": review_list,
        "related_products": [serialize_product(rp) for rp in related],
    }


@router.get("/farmers")
def list_public_farmers(
    state: Optional[str] = Query(default=None),
    verified_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    stmt = (
        select(FarmerProfile)
        .join(User, FarmerProfile.user_id == User.id)
        .options(joinedload(FarmerProfile.user), joinedload(FarmerProfile.farms))
        .where(User.is_active == True, User.is_suspended == False, FarmerProfile.onboarding_completed == True)
    )
    if state:
        stmt = stmt.where(func.lower(FarmerProfile.state) == state.strip().lower())
    if verified_only:
        stmt = stmt.where(FarmerProfile.verification_status == "verified")

    farmers = db.scalars(stmt).unique().all()
    out = []
    for f in farmers:
        active_count = db.scalar(
            select(func.count()).select_from(Product).where(Product.farmer_id == f.id, Product.listing_status == "active")
        ) or 0
        out.append(
            {
                "id": f.id,
                "user_id": f.user_id,
                "full_name": f.user.full_name,
                "avatar_url": f.user.avatar_url,
                "village": f.village,
                "district": f.district,
                "state": f.state,
                "pincode": f.pincode,
                "verification_status": f.verification_status,
                "bio": f.bio,
                "products_cultivated": f.products_cultivated or [],
                "rating_avg": float(f.rating_avg),
                "rating_count": f.rating_count,
                "completed_orders_count": f.completed_orders_count,
                "active_products_count": active_count,
                "primary_farm": (
                    {
                        "id": f.farms[0].id,
                        "farm_name": f.farms[0].farm_name,
                        "size_acres": float(f.farms[0].size_acres) if f.farms[0].size_acres else None,
                    }
                    if f.farms
                    else None
                ),
            }
        )
    return out


@router.get("/farmers/{farmer_id}")
def get_public_farmer_profile(farmer_id: int, db: Session = Depends(get_db)):
    f = db.scalar(
        select(FarmerProfile)
        .options(joinedload(FarmerProfile.user), joinedload(FarmerProfile.farms))
        .where(FarmerProfile.id == farmer_id)
    )
    if not f or not f.user or not f.user.is_active or f.user.is_suspended:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farmer profile not found.")

    products = db.scalars(
        select(Product)
        .options(
            joinedload(Product.inventory),
            joinedload(Product.images),
            joinedload(Product.category),
            joinedload(Product.farm),
            joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .where(Product.farmer_id == f.id, Product.listing_status == "active")
    ).unique().all()

    reviews = db.scalars(
        select(Review).where(Review.farmer_id == f.id, Review.moderation_status == "visible").order_by(Review.created_at.desc())
    ).all()

    return {
        "farmer": {
            "id": f.id,
            "user_id": f.user_id,
            "full_name": f.user.full_name,
            "avatar_url": f.user.avatar_url,
            "village": f.village,
            "district": f.district,
            "state": f.state,
            "pincode": f.pincode,
            "bio": f.bio,
            "years_experience": f.years_experience,
            "products_cultivated": f.products_cultivated or [],
            "verification_status": f.verification_status,
            "rating_avg": float(f.rating_avg),
            "rating_count": f.rating_count,
            "completed_orders_count": f.completed_orders_count,
            "farms": [
                {
                    "id": fm.id,
                    "farm_name": fm.farm_name,
                    "village": fm.village,
                    "district": fm.district,
                    "state": fm.state,
                    "pincode": fm.pincode,
                    "size_acres": float(fm.size_acres) if fm.size_acres else None,
                    "irrigation_type": fm.irrigation_type,
                    "delivery_available": fm.delivery_available,
                    "pickup_available": fm.pickup_available,
                    "delivery_fee": float(fm.delivery_fee),
                    "min_order_value": float(fm.min_order_value),
                    "serviceable_pincodes": fm.serviceable_pincodes or [],
                }
                for fm in f.farms
            ],
        },
        "products": [serialize_product(p) for p in products],
        "reviews": [
            {
                "id": r.id,
                "rating": r.rating,
                "title": r.title,
                "comment": r.comment,
                "is_verified_purchase": r.is_verified_purchase,
                "created_at": r.created_at.isoformat(),
            }
            for r in reviews[:10]
        ],
    }


@router.post("/serviceability/check")
def check_delivery_serviceability(
    farm_id: int,
    pincode: str,
    fulfilment_method: str = "delivery",
    subtotal: Decimal = Decimal("200.00"),
    db: Session = Depends(get_db),
):
    farm = db.get(Farm, farm_id)
    if not farm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found.")
    res = check_farm_serviceability(
        farm,
        buyer_pincode=pincode,
        fulfilment_method=fulfilment_method,
        subtotal=subtotal,
    )
    return {
        "serviceable": res.serviceable,
        "fulfilment_method": res.fulfilment_method,
        "delivery_fee": float(res.delivery_fee),
        "estimated_prep_hours": res.estimated_prep_hours,
        "logistics_provider": res.logistics_provider,
        "message": res.message,
    }
