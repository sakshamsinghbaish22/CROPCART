import io
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Category, InventoryReservation, ProductInventory, User  # noqa: E402


def _make_jpeg_bytes(color=(215, 50, 42), size=(450, 450)) -> bytes:
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


@pytest.fixture(scope="module")
def test_env(tmp_path_factory):
    tmp_dir = tmp_path_factory.mktemp("cropcart_test")
    db_file = tmp_dir / "test_cropcart.db"
    storage_dir = tmp_dir / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    settings = get_settings()
    settings.LOCAL_STORAGE_DIR = str(storage_dir)
    settings.RATE_LIMIT_ENABLED = False

    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def set_pragma(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    # Seed base categories and an Admin user
    db = TestingSessionLocal()
    try:
        db.add_all([
            Category(name="Vegetables", slug="vegetables", icon_name="Carrot", sort_order=1),
            Category(name="Fruits", slug="fruits", icon_name="Apple", sort_order=2),
            Category(name="Grains", slug="grains", icon_name="Wheat", sort_order=3),
        ])
        admin = User(
            full_name="Test Admin",
            phone="+919900099000",
            email="admin@test.cropcart",
            password_hash=hash_password("AdminPass@123"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
    finally:
        db.close()

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSessionLocal
    app.dependency_overrides.clear()


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_full_cropcart_journeys_1_to_12(test_env):
    client = TestClient(app)

    # Login Admin
    res = client.post("/api/v1/auth/login", json={"identifier": "admin@test.cropcart", "password": "AdminPass@123"})
    assert res.status_code == 200
    admin_token = res.json()["access_token"]

    # ==========================================================
    # TEST 1: Farmer registration, onboarding, verification, admin approval
    # ==========================================================
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Farmer One",
            "phone": "+919810000001",
            "email": "f1@cropcart.in",
            "password": "Password@123",
            "role": "farmer",
            "pincode": "422209",
        },
    )
    assert res.status_code == 201
    f1_token = res.json()["access_token"]
    assert res.json()["verification_status"] == "not_submitted"

    res = client.put(
        "/api/v1/farmer/onboarding",
        headers=_auth_headers(f1_token),
        json={
            "full_name": "Farmer One",
            "village": "Pimpalgaon",
            "district": "Nashik",
            "state": "Maharashtra",
            "pincode": "422209",
            "products_cultivated": ["Tomatoes"],
            "farm": {
                "farm_name": "Nashik Red Farm",
                "village": "Pimpalgaon",
                "district": "Nashik",
                "state": "Maharashtra",
                "pincode": "422209",
                "serviceable_pincodes": ["422209", "400001"],
                "delivery_fee": 40,
                "min_order_value": 50,
            },
        },
    )
    assert res.status_code == 200
    f1_profile = res.json()
    f1_id = f1_profile["id"]
    f1_farm_id = f1_profile["farms"][0]["id"]

    # Upload verification document (private storage)
    doc_res = client.post(
        "/api/v1/farmer/verification/documents",
        headers=_auth_headers(f1_token),
        data={"doc_type": "farmer_id_card"},
        files={"file": ("card.jpg", _make_jpeg_bytes(), "image/jpeg")},
    )
    assert doc_res.status_code == 201
    doc_id = doc_res.json()["id"]

    sub_res = client.post("/api/v1/farmer/verification/submit", headers=_auth_headers(f1_token))
    assert sub_res.status_code == 200
    assert sub_res.json()["verification_status"] == "pending"

    # Admin approves farmer
    ver_res = client.post(
        f"/api/v1/admin/farmers/{f1_id}/verify",
        headers=_auth_headers(admin_token),
        json={"decision": "verified", "notes": "Documents verified cleanly."},
    )
    assert ver_res.status_code == 200
    assert ver_res.json()["verification_status"] == "verified"

    # Farmer sees verified status
    me_f1 = client.get("/api/v1/farmer/profile", headers=_auth_headers(f1_token))
    assert me_f1.json()["verification_status"] == "verified"

    # Also register and verify Farmer Two for multi-farmer checkout
    f2_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Farmer Two", "phone": "+919810000002", "password": "Password@123", "role": "farmer"},
    )
    f2_token = f2_reg.json()["access_token"]
    f2_onb = client.put(
        "/api/v1/farmer/onboarding",
        headers=_auth_headers(f2_token),
        json={
            "full_name": "Farmer Two",
            "village": "Junnar",
            "district": "Pune",
            "state": "Maharashtra",
            "pincode": "410502",
            "farm": {
                "farm_name": "Pune Green Farm",
                "village": "Junnar",
                "district": "Pune",
                "state": "Maharashtra",
                "pincode": "410502",
                "serviceable_pincodes": ["410502", "400001"],
                "delivery_fee": 35,
                "min_order_value": 50,
            },
        },
    ).json()
    client.post(
        f"/api/v1/admin/farmers/{f2_onb['id']}/verify",
        headers=_auth_headers(admin_token),
        json={"decision": "verified", "notes": "Approved"},
    )

    # ==========================================================
    # TEST 2 & 10: Product listing, Image Upload, AI Quality Grading, Pricing
    # ==========================================================
    img_bytes = _make_jpeg_bytes((220, 48, 38), (500, 500))
    qa_res = client.post(
        "/api/v1/ai/quality-assess",
        headers=_auth_headers(f1_token),
        data={"crop_type": "Tomatoes"},
        files={"file": ("tomato.jpg", img_bytes, "image/jpeg")},
    )
    assert qa_res.status_code == 200
    qa_json = qa_res.json()
    assert qa_json["assessment_mode"] == "prototype_cv_heuristic"
    assert qa_json["suggested_grade"] in ("A", "B", "C")
    assert "pesticide" in qa_json["disclaimer"].lower()

    price_res = client.post(
        "/api/v1/ai/pricing/recommend",
        headers=_auth_headers(f1_token),
        json={"crop_name": "Tomatoes", "grade": qa_json["suggested_grade"], "unit": "kg", "quantity": 50},
    )
    assert price_res.status_code == 200
    assert price_res.json()["suggested_regular_price"] > 0

    cats = client.get("/api/v1/marketplace/categories").json()
    veg_cat_id = next(c["id"] for c in cats if c["slug"] == "vegetables")

    p1_res = client.post(
        "/api/v1/farmer/products",
        headers=_auth_headers(f1_token),
        json={
            "farm_id": f1_farm_id,
            "category_id": veg_cat_id,
            "name": "Fresh Nashik Tomatoes",
            "variety": "Vaishali",
            "description": "Sun-ripened Nashik tomatoes harvested fresh.",
            "price_per_unit": 40,
            "unit": "kg",
            "available_quantity": 25,
            "min_order_qty": 2,
            "is_bulk_available": True,
            "bulk_min_qty": 10,
            "bulk_price_per_unit": 34,
            "ai_grade": qa_json["suggested_grade"],
            "farmer_confirmed_grade": "A",
            "quality_assessment_id": qa_json["id"],
            "image_urls": [qa_json["image_url"]],
        },
    )
    assert p1_res.status_code == 201
    p1 = p1_res.json()
    assert p1["listing_status"] == "active"

    p2_res = client.post(
        "/api/v1/farmer/products",
        headers=_auth_headers(f2_token),
        json={
            "farm_id": f2_onb["farms"][0]["id"],
            "category_id": veg_cat_id,
            "name": "Pune Red Tomatoes",
            "variety": "Desi",
            "description": "Firm red tomatoes from Pune district.",
            "price_per_unit": 45,
            "unit": "kg",
            "available_quantity": 20,
            "min_order_qty": 1,
            "farmer_confirmed_grade": "B",
        },
    )
    assert p2_res.status_code == 201
    p2 = p2_res.json()

    # ==========================================================
    # TEST 3: Buyer discovery, search, filtering, unit-safe compare
    # ==========================================================
    b1_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Buyer Consumer", "phone": "+919820000001", "password": "Password@123", "role": "buyer", "buyer_type": "consumer"},
    )
    assert b1_reg.status_code == 201
    b1_token = b1_reg.json()["access_token"]

    search_res = client.get("/api/v1/marketplace/products?q=tomatoes&verified_only=true&sort=price_asc")
    assert search_res.status_code == 200
    assert search_res.json()["total"] >= 2

    cmp_res = client.get(f"/api/v1/marketplace/products/compare?ids={p1['id']},{p2['id']}")
    assert cmp_res.status_code == 200
    assert "kg" in cmp_res.json()["groups_by_unit"]

    det_res = client.get(f"/api/v1/marketplace/products/{p1['id']}")
    assert det_res.status_code == 200
    assert det_res.json()["product"]["id"] == p1["id"]

    # ==========================================================
    # TEST 4: Multi-farmer cart & split checkout + seller isolation
    # ==========================================================
    assert client.post("/api/v1/cart/items", headers=_auth_headers(b1_token), json={"product_id": p1["id"], "quantity": 3, "fulfilment_preference": "delivery"}).status_code == 201
    assert client.post("/api/v1/cart/items", headers=_auth_headers(b1_token), json={"product_id": p2["id"], "quantity": 2, "fulfilment_preference": "delivery"}).status_code == 201

    chk_res = client.post(
        "/api/v1/checkout",
        headers=_auth_headers(b1_token),
        json={
            "shipping_address": {
                "recipient_name": "Buyer Consumer",
                "phone": "+919820000001",
                "address_line": "12 Marine Drive",
                "city": "Mumbai",
                "district": "Mumbai",
                "state": "Maharashtra",
                "pincode": "400001",
            },
            "idempotency_key": "test-multi-farmer-1",
        },
    )
    assert chk_res.status_code == 201
    group = chk_res.json()
    assert len(group["orders"]) == 2
    assert group["grand_total"] == pytest.approx(3 * 40 + 40 + 2 * 45 + 35)

    ord_f1_id = next(o["id"] for o in group["orders"] if o["farmer_id"] == f1_id)
    ord_f2_id = next(o["id"] for o in group["orders"] if o["farmer_id"] == f2_onb["id"])

    # Verify Seller Isolation: Farmer 1 sees only ord_f1_id and is blocked from ord_f2_id
    f1_orders = client.get("/api/v1/orders", headers=_auth_headers(f1_token)).json()
    assert [o["id"] for o in f1_orders] == [ord_f1_id]
    assert client.get(f"/api/v1/orders/{ord_f2_id}", headers=_auth_headers(f1_token)).status_code == 403

    # ==========================================================
    # TEST 6: Demo Payment success & failure flows
    # ==========================================================
    fail_pay = client.post(
        "/api/v1/payments/demo/pay",
        headers=_auth_headers(b1_token),
        json={"checkout_group_id": group["id"], "outcome": "fail", "idempotency_key": "pay-fail-1"},
    )
    assert fail_pay.status_code == 200
    assert fail_pay.json()["status"] == "failed"

    ok_pay = client.post(
        "/api/v1/payments/demo/pay",
        headers=_auth_headers(b1_token),
        json={"checkout_group_id": group["id"], "outcome": "success", "idempotency_key": "pay-ok-1"},
    )
    assert ok_pay.status_code == 200
    assert ok_pay.json()["status"] == "paid"
    assert ok_pay.json()["is_simulated"] is True

    # Verify order payment_status updated
    assert client.get(f"/api/v1/orders/{ord_f1_id}", headers=_auth_headers(b1_token)).json()["payment_status"] == "paid"

    # ==========================================================
    # TEST 7 & 12: Order fulfilment lifecycle + Verified Review + Duplicate block
    # ==========================================================
    for nxt in ["accepted", "processing", "out_for_delivery", "delivered"]:
        tr = client.post(f"/api/v1/orders/{ord_f1_id}/transition", headers=_auth_headers(f1_token), json={"next_status": nxt})
        assert tr.status_code == 200
        assert tr.json()["order_status"] == nxt

    comp = client.post(f"/api/v1/orders/{ord_f1_id}/transition", headers=_auth_headers(b1_token), json={"next_status": "completed"})
    assert comp.status_code == 200
    assert comp.json()["order_status"] == "completed"

    rev = client.post(
        "/api/v1/reviews",
        headers=_auth_headers(b1_token),
        json={"order_id": ord_f1_id, "product_id": p1["id"], "rating": 5, "title": "Super fresh", "comment": "Crisp and ripe."},
    )
    assert rev.status_code == 201
    assert rev.json()["is_verified_purchase"] is True
    # Duplicate review blocked
    dup_rev = client.post(
        "/api/v1/reviews",
        headers=_auth_headers(b1_token),
        json={"order_id": ord_f1_id, "product_id": p1["id"], "rating": 4, "title": "Again"},
    )
    assert dup_rev.status_code == 409

    # ==========================================================
    # TEST 8: Cancellation & Refund + Inventory Restoration
    # ==========================================================
    inv_before_cancel = float(client.get(f"/api/v1/marketplace/products/{p2['id']}").json()["product"]["available_quantity"])
    cancel_res = client.post(
        f"/api/v1/orders/{ord_f2_id}/transition",
        headers=_auth_headers(b1_token),
        json={"next_status": "cancelled", "note": "Need to reschedule"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["order_status"] == "cancelled"
    inv_after_cancel = float(client.get(f"/api/v1/marketplace/products/{p2['id']}").json()["product"]["available_quantity"])
    assert inv_after_cancel == pytest.approx(inv_before_cancel + 2.0)

    refunds = client.get("/api/v1/admin/refunds", headers=_auth_headers(admin_token)).json()
    ord2_refund = next(r for r in refunds if r["order_id"] == ord_f2_id)
    ref_res = client.post(
        f"/api/v1/admin/refunds/{ord2_refund['id']}/resolve",
        headers=_auth_headers(admin_token),
        json={"status": "processed", "notes": "Simulated refund approved"},
    )
    assert ref_res.status_code == 200
    assert ref_res.json()["status"] == "processed"

    # ==========================================================
    # TEST 5: Simultaneous purchases & reservation expiry restoration
    # ==========================================================
    # p2 currently has 20 kg available; fire 3 simultaneous checkouts for 10 kg each -> max 2 succeed, 1+ rejected without negative stock!
    def attempt_buy(idx: int):
        c = TestClient(app)
        reg = c.post(
            "/api/v1/auth/register",
            json={"full_name": f"Race Buyer {idx}", "phone": f"+91983000000{idx}", "password": "Password@123", "role": "buyer"},
        )
        tok = reg.json()["access_token"]
        c.post("/api/v1/cart/items", headers=_auth_headers(tok), json={"product_id": p2["id"], "quantity": 10})
        return c.post(
            "/api/v1/checkout",
            headers=_auth_headers(tok),
            json={
                "shipping_address": {
                    "recipient_name": "Race Buyer",
                    "phone": f"+91983000000{idx}",
                    "address_line": "10 MG Rd",
                    "city": "Mumbai",
                    "district": "Mumbai",
                    "state": "Maharashtra",
                    "pincode": "400001",
                }
            },
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(attempt_buy, [1, 2, 3]))
    success_count = sum(1 for r in results if r.status_code == 201)
    assert success_count <= 2

    db = test_env()
    try:
        inv_p2 = db.query(ProductInventory).filter(ProductInventory.product_id == p2["id"]).one()
        assert inv_p2.available_quantity >= Decimal("0.000")
        # Force expire active unpaid reservations and verify stock restores cleanly
        active_res = db.query(InventoryReservation).filter(
            InventoryReservation.product_id == p2["id"],
            InventoryReservation.status == "active",
        ).all()
        for r in active_res:
            r.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    finally:
        db.close()

    rel_res = client.post("/api/v1/checkout/release-expired-reservations", headers=_auth_headers(admin_token))
    assert rel_res.status_code == 200
    assert rel_res.json()["released_count"] >= 1
    assert float(client.get(f"/api/v1/marketplace/products/{p2['id']}").json()["product"]["available_quantity"]) == pytest.approx(20.0)

    # ==========================================================
    # TEST 9: Business Buyer bulk quote & minimum order validation
    # ==========================================================
    biz_reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Hotel Manager",
            "phone": "+919840000001",
            "password": "Password@123",
            "role": "buyer",
            "buyer_type": "business",
            "business_name": "Deccan Kitchen",
        },
    )
    assert biz_reg.status_code == 201
    biz_token = biz_reg.json()["access_token"]

    # Below min_order_qty (2 kg for p1) should fail
    bad_qty = client.post("/api/v1/cart/items", headers=_auth_headers(biz_token), json={"product_id": p1["id"], "quantity": 1})
    assert bad_qty.status_code == 400

    # Quote request succeeds for business buyer
    q_res = client.post(
        "/api/v1/buyer/quotes",
        headers=_auth_headers(biz_token),
        json={"product_id": p1["id"], "requested_qty": 15, "target_price": 32, "delivery_pincode": "400001"},
    )
    assert q_res.status_code == 201

    # Bulk tier auto-applies for 10+ kg on p1 (₹34/kg instead of ₹40/kg)
    client.post("/api/v1/cart/items", headers=_auth_headers(biz_token), json={"product_id": p1["id"], "quantity": 10})
    cart_biz = client.get("/api/v1/cart", headers=_auth_headers(biz_token)).json()
    assert cart_biz["farmer_groups"][0]["items"][0]["unit_price"] == pytest.approx(34.0)

    # ==========================================================
    # TEST 10: Remaining AI endpoints (Demand, Matching, Assistant)
    # ==========================================================
    dem = client.get("/api/v1/ai/demand/insights", headers=_auth_headers(f1_token))
    assert dem.status_code == 200
    assert dem.json()["is_demo_estimate"] is True

    mt = client.post("/api/v1/ai/matching/recommend", json={"crop_query": "Tomatoes", "pincode": "400001"})
    assert mt.status_code == 200
    assert len(mt.json()["recommendations"]) >= 1

    ast_f = client.post("/api/v1/ai/assistant/query", headers=_auth_headers(f1_token), json={"query": "What are my total earnings?"})
    assert ast_f.status_code == 200
    assert "earnings" in ast_f.json()["answer"].lower()

    ast_b = client.post("/api/v1/ai/assistant/query", headers=_auth_headers(b1_token), json={"query": "Compare tomato prices"})
    assert ast_b.status_code == 200
    assert "per kg" in ast_b.json()["answer"].lower()

    # ==========================================================
    # TEST 11: Security & Authorization Enforcement
    # ==========================================================
    # Buyer cannot access admin endpoints
    assert client.get("/api/v1/admin/dashboard", headers=_auth_headers(b1_token)).status_code == 403
    # Farmer cannot access admin endpoints
    assert client.post(f"/api/v1/admin/farmers/{f1_id}/verify", headers=_auth_headers(f1_token), json={"decision": "verified", "notes": "hack"}).status_code == 403
    # Buyer cannot download private farmer verification document
    assert client.get(f"/api/v1/storage/private/verification/{doc_id}", headers=_auth_headers(b1_token)).status_code == 403
    # Unauthenticated fresh client cannot access private verification document
    anon = TestClient(app)
    assert anon.get(f"/api/v1/storage/private/verification/{doc_id}").status_code == 401
    # Cookie-authenticated state change without CSRF header is blocked (403)
    assert client.post("/api/v1/cart/items", json={"product_id": p1["id"], "quantity": 2}).status_code == 403
    # Public registration as admin is blocked, and DB enforces strictly one admin account
    assert anon.post("/api/v1/auth/register", json={"full_name": "Rogue Admin", "phone": "+919899999999", "password": "Password@123", "role": "admin"}).status_code == 422
    from sqlalchemy.exc import IntegrityError
    db = test_env()
    try:
        db.add(User(full_name="Second Admin", phone="+919899999998", password_hash=hash_password("Pass@1234"), role="admin"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()
    # Farmer 2 cannot modify Farmer 1's product
    assert client.patch(f"/api/v1/farmer/products/{p1['id']}", headers=_auth_headers(f2_token), json={"price_per_unit": 1}).status_code == 404

    # ==========================================================
    # TEST 12: Support Ticket & Order Dispute Resolution
    # ==========================================================
    tkt = client.post(
        "/api/v1/support/tickets",
        headers=_auth_headers(b1_token),
        data={"category": "order_issue", "subject": "Crate pickup query", "description": "Checking crate return policy on completed order."},
    )
    assert tkt.status_code == 201

    dsp = client.post(
        "/api/v1/disputes",
        headers=_auth_headers(b1_token),
        data={"order_id": ord_f1_id, "reason": "Packaging bruised 1kg", "description": "Minor crate bruising observed during transit."},
    )
    assert dsp.status_code == 201
    dsp_id = dsp.json()["id"]

    res_dsp = client.post(
        f"/api/v1/admin/disputes/{dsp_id}/resolve",
        headers=_auth_headers(admin_token),
        json={"status": "resolved_no_refund", "refund_eligible": False, "admin_notes": "Resolved with farmer credit guidance."},
    )
    assert res_dsp.status_code == 200
    assert res_dsp.json()["status"] == "resolved_no_refund"
