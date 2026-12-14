from decimal import Decimal
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.deps import require_roles
from app.db.session import get_db
from app.models.catalog import Product
from app.models.commerce import Cart, CartItem
from app.models.user import FarmerProfile, User
from app.schemas.cart_order import CartItemAddRequest, CartItemUpdateRequest
from app.services.checkout import money, resolve_effective_unit_price
from app.services.inventory import release_expired_reservations

router = APIRouter(prefix="/cart", tags=["Shopping Cart"])


def _get_or_create_cart(db: Session, user_id: int) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user_id))
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.flush()
    return cart


def _serialize_cart(db: Session, cart: Cart) -> dict:
    release_expired_reservations(db)
    items = db.scalars(
        select(CartItem)
        .options(
            joinedload(CartItem.product).joinedload(Product.inventory),
            joinedload(CartItem.product).joinedload(Product.images),
            joinedload(CartItem.product).joinedload(Product.farm),
            joinedload(CartItem.product).joinedload(Product.farmer).joinedload(FarmerProfile.user),
        )
        .where(CartItem.cart_id == cart.id)
    ).unique().all()

    farmer_groups: Dict[int, dict] = {}
    grand_subtotal = Decimal("0.00")
    warnings = []

    for ci in items:
        p = ci.product
        if not p:
            continue
        avail = Decimal(p.inventory.available_quantity) if p.inventory else Decimal("0.000")
        qty = Decimal(ci.quantity)
        unit_price = resolve_effective_unit_price(p, qty)
        line_total = money(unit_price * qty)
        grand_subtotal += line_total

        if p.listing_status != "active" or avail < qty:
            warnings.append(f"'{p.name}' has {avail} {p.unit} available (requested {qty}).")

        primary_img = next((img.image_url for img in p.images if img.is_primary), None) or (
            p.images[0].image_url if p.images else None
        )

        f_id = p.farmer_id
        if f_id not in farmer_groups:
            farmer_groups[f_id] = {
                "farmer_id": f_id,
                "farmer_name": p.farmer.user.full_name if p.farmer and p.farmer.user else "Farmer",
                "farm_id": p.farm_id,
                "farm_name": p.farm.farm_name if p.farm else "",
                "farm_pincode": p.farm.pincode if p.farm else p.pincode,
                "delivery_available": p.farm.delivery_available if p.farm else True,
                "pickup_available": p.farm.pickup_available if p.farm else True,
                "delivery_fee": float(p.farm.delivery_fee) if p.farm else 0.0,
                "min_order_value": float(p.farm.min_order_value) if p.farm else 0.0,
                "serviceable_pincodes": list(p.farm.serviceable_pincodes or []) if p.farm else [],
                "farmer_subtotal": 0.0,
                "items": [],
            }

        farmer_groups[f_id]["farmer_subtotal"] = float(
            money(Decimal(str(farmer_groups[f_id]["farmer_subtotal"])) + line_total)
        )
        farmer_groups[f_id]["items"].append(
            {
                "id": ci.id,
                "product_id": p.id,
                "product_name": p.name,
                "variety": p.variety,
                "unit": p.unit,
                "quantity": float(qty),
                "min_order_qty": float(p.min_order_qty),
                "max_order_qty": float(p.max_order_qty) if p.max_order_qty else None,
                "available_quantity": float(avail),
                "unit_price": float(unit_price),
                "is_bulk_price_applied": unit_price < Decimal(p.price_per_unit),
                "line_total": float(line_total),
                "fulfilment_preference": ci.fulfilment_preference,
                "grade": p.farmer_confirmed_grade or p.ai_grade,
                "image_url": primary_img,
                "listing_status": p.listing_status,
            }
        )

    return {
        "cart_id": cart.id,
        "item_count": len(items),
        "farmer_count": len(farmer_groups),
        "subtotal": float(money(grand_subtotal)),
        "warnings": warnings,
        "farmer_groups": list(farmer_groups.values()),
    }


@router.get("")
def get_cart(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    db.commit()
    return _serialize_cart(db, cart)


@router.post("/items", status_code=status.HTTP_201_CREATED)
def add_cart_item(
    payload: CartItemAddRequest,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    release_expired_reservations(db)
    product = db.scalar(
        select(Product)
        .options(joinedload(Product.inventory), joinedload(Product.farmer))
        .where(Product.id == payload.product_id)
    )
    if not product or product.listing_status != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active product not found.")

    if product.farmer and product.farmer.user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot add your own product to cart.")

    cart = _get_or_create_cart(db, current_user.id)
    existing = db.scalar(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product.id)
    )
    new_qty = Decimal(payload.quantity) + (Decimal(existing.quantity) if existing else Decimal("0"))

    if new_qty < Decimal(product.min_order_qty):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Minimum order quantity for {product.name} is {product.min_order_qty} {product.unit}.",
        )
    if product.max_order_qty is not None and new_qty > Decimal(product.max_order_qty):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum order quantity for {product.name} is {product.max_order_qty} {product.unit}.",
        )
    avail = Decimal(product.inventory.available_quantity) if product.inventory else Decimal("0")
    if new_qty > avail:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only {avail} {product.unit} available in stock.",
        )

    if existing:
        existing.quantity = new_qty
        existing.fulfilment_preference = payload.fulfilment_preference
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                product_id=product.id,
                quantity=new_qty,
                fulfilment_preference=payload.fulfilment_preference,
            )
        )

    db.commit()
    return _serialize_cart(db, cart)


@router.patch("/items/{item_id}")
def update_cart_item(
    item_id: int,
    payload: CartItemUpdateRequest,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    item = db.scalar(select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id))
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")

    product = db.scalar(select(Product).options(joinedload(Product.inventory)).where(Product.id == item.product_id))
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    qty = Decimal(payload.quantity)
    if qty < Decimal(product.min_order_qty):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Minimum order quantity is {product.min_order_qty} {product.unit}.",
        )
    avail = Decimal(product.inventory.available_quantity) if product.inventory else Decimal("0")
    if qty > avail:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Only {avail} {product.unit} available.")

    item.quantity = qty
    if payload.fulfilment_preference:
        item.fulfilment_preference = payload.fulfilment_preference

    db.commit()
    return _serialize_cart(db, cart)


@router.delete("/items/{item_id}")
def remove_cart_item(
    item_id: int,
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    item = db.scalar(select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id))
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")
    db.delete(item)
    db.commit()
    return _serialize_cart(db, cart)


@router.delete("")
def clear_cart(
    current_user: User = Depends(require_roles("buyer")),
    db: Session = Depends(get_db),
):
    cart = _get_or_create_cart(db, current_user.id)
    for ci in list(cart.items):
        db.delete(ci)
    db.commit()
    return _serialize_cart(db, cart)
