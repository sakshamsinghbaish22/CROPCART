from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.catalog import InventoryReservation, Product, ProductInventory

settings = get_settings()


def release_expired_reservations(db: Session) -> int:
    """Release expired unpaid inventory reservations back into available stock."""
    now = datetime.now(timezone.utc)
    expired = db.scalars(
        select(InventoryReservation).where(
            InventoryReservation.status == "active",
            InventoryReservation.expires_at <= now,
        )
    ).all()

    count = 0
    for res in expired:
        res.status = "expired"
        inv = db.scalar(select(ProductInventory).where(ProductInventory.product_id == res.product_id))
        if inv:
            inv.available_quantity = Decimal(inv.available_quantity) + Decimal(res.quantity)
            inv.reserved_quantity = max(Decimal("0.000"), Decimal(inv.reserved_quantity) - Decimal(res.quantity))
            product = db.get(Product, res.product_id)
            if product and product.listing_status == "sold_out" and inv.available_quantity > 0:
                product.listing_status = "active"
        count += 1

    if count:
        db.flush()
    return count


def reserve_stock_atomic(
    db: Session,
    *,
    product_id: int,
    quantity: Decimal,
    checkout_group_id: int,
    buyer_id: int,
) -> InventoryReservation:
    """Atomically reserve stock preventing negative inventory under concurrent checkouts."""
    qty = Decimal(quantity).quantize(Decimal("0.001"))
    if qty <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quantity must be positive.")

    # Lock inventory row on dialects supporting SELECT FOR UPDATE (PostgreSQL)
    stmt_lock = select(ProductInventory).where(ProductInventory.product_id == product_id)
    if db.bind and db.bind.dialect.name != "sqlite":
        stmt_lock = stmt_lock.with_for_update()
    inv = db.scalar(stmt_lock)

    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory record not found.")

    # Atomic conditional UPDATE prevents race conditions across both SQLite and PostgreSQL
    res_update = db.execute(
        update(ProductInventory)
        .where(
            ProductInventory.product_id == product_id,
            ProductInventory.available_quantity >= qty,
        )
        .values(
            available_quantity=ProductInventory.available_quantity - qty,
            reserved_quantity=ProductInventory.reserved_quantity + qty,
        )
    )
    if res_update.rowcount != 1:
        db.refresh(inv)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Insufficient stock for product #{product_id}. Available: {inv.available_quantity}.",
        )

    db.refresh(inv)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.RESERVATION_TTL_MINUTES)
    reservation = InventoryReservation(
        product_id=product_id,
        checkout_group_id=checkout_group_id,
        buyer_id=buyer_id,
        quantity=qty,
        status="active",
        expires_at=expires_at,
    )
    db.add(reservation)
    db.flush()
    return reservation


def convert_group_reservations_to_sold(db: Session, checkout_group_id: int) -> None:
    reservations = db.scalars(
        select(InventoryReservation).where(
            InventoryReservation.checkout_group_id == checkout_group_id,
            InventoryReservation.status == "active",
        )
    ).all()

    for res in reservations:
        res.status = "converted"
        inv = db.scalar(select(ProductInventory).where(ProductInventory.product_id == res.product_id))
        if inv:
            qty = Decimal(res.quantity)
            inv.reserved_quantity = max(Decimal("0.000"), Decimal(inv.reserved_quantity) - qty)
            inv.total_sold_quantity = Decimal(inv.total_sold_quantity) + qty
            product = db.get(Product, res.product_id)
            if product and inv.available_quantity <= 0 and inv.reserved_quantity <= 0:
                product.listing_status = "sold_out"
    db.flush()


def restore_inventory_for_order_items(db: Session, order) -> None:
    """Restore reserved or sold stock when an eligible order is cancelled or rejected."""
    for item in order.items:
        if not item.product_id:
            continue
        qty = Decimal(item.quantity)
        inv = db.scalar(select(ProductInventory).where(ProductInventory.product_id == item.product_id))
        if not inv:
            continue

        res = db.get(InventoryReservation, item.reservation_id) if item.reservation_id else None
        if res is not None:
            if res.status in ("released", "expired"):
                # Idempotent guard: stock was already restored or expired back into available_quantity
                continue
            if res.status == "active":
                res.status = "released"
                inv.reserved_quantity = max(Decimal("0.000"), Decimal(inv.reserved_quantity) - qty)
                inv.available_quantity = Decimal(inv.available_quantity) + qty
            elif res.status == "converted":
                res.status = "released"
                inv.total_sold_quantity = max(Decimal("0.000"), Decimal(inv.total_sold_quantity) - qty)
                inv.available_quantity = Decimal(inv.available_quantity) + qty
        else:
            inv.available_quantity = Decimal(inv.available_quantity) + qty

        product = db.get(Product, item.product_id)
        if product and product.listing_status == "sold_out" and inv.available_quantity > 0:
            product.listing_status = "active"
    db.flush()
