#!/usr/bin/env python3
"""
CROPCART — Comprehensive Demonstration Database Seeding Script

Creates realistic Indian agritech demonstration data:
- 6 categories (Fruits, Vegetables, Grains, Pulses, Spices, Other Agricultural Produce)
- 10 farmers across major Indian agricultural regions (9 verified, 1 pending verification)
- 22 agricultural products with real local generated produce images
- 3 individual consumers & 2 business buyers
- 1 administrator account
- Multi-farmer checkout groups, seller orders, simulated payments, verified-purchase reviews,
  notifications, conversations, support tickets, and clearly labelled AI demo records.

Usage:
    python3 scripts/seed_db.py
    python3 scripts/seed_db.py --if-empty
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func, select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import (  # noqa: E402
    Base,
    BusinessProfile,
    BuyerProfile,
    Cart,
    Category,
    CheckoutGroup,
    CommissionRecord,
    Conversation,
    DeliveryRecord,
    DemandForecast,
    Farm,
    FarmerPayout,
    FarmerProfile,
    Message,
    Notification,
    NotificationPreference,
    Order,
    OrderItem,
    Payment,
    PlatformSetting,
    PricingRecommendation,
    Product,
    ProductImage,
    ProductInventory,
    QualityAssessment,
    Review,
    SupportTicket,
    User,
    VerificationDocument,
)
from app.services.storage import get_storage_backend  # noqa: E402


def _make_produce_image(filename: str, primary_rgb: tuple, accent_rgb: tuple, bg_rgb: tuple, shape: str) -> str:
    """Generate clean, warm studio-style produce visuals stored locally in CropCart storage."""
    w, h = 640, 480
    img = Image.new("RGB", (w, h), bg_rgb)
    draw = ImageDraw.Draw(img)

    # Subtle radial warm tabletop shadow
    draw.ellipse((110, 310, 530, 420), fill=tuple(max(0, c - 26) for c in bg_rgb))

    # Draw illustrative produce cluster
    if shape == "cluster":
        positions = [(220, 210, 78), (335, 190, 86), (420, 240, 74), (275, 280, 82)]
        for cx, cy, r in positions:
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=primary_rgb)
            draw.ellipse((cx - r + 18, cy - r + 14, cx - r + 48, cy - r + 42), fill=accent_rgb)
            draw.polygon([(cx - 8, cy - r + 6), (cx + 10, cy - r - 12), (cx + 18, cy - r + 8)], fill=(45, 115, 62))
    elif shape == "mango":
        for cx, cy in [(250, 230), (370, 225)]:
            draw.ellipse((cx - 72, cy - 92, cx + 72, cy + 88), fill=primary_rgb)
            draw.ellipse((cx - 42, cy - 58, cx + 25, cy + 12), fill=accent_rgb)
            draw.line((cx, cy - 92, cx + 10, cy - 118), fill=(72, 92, 46), width=6)
    elif shape == "banana":
        for i in range(4):
            ox = i * 32
            draw.arc((160 + ox, 120, 400 + ox, 340), start=200, end=355, fill=primary_rgb, width=36)
            draw.arc((165 + ox, 125, 395 + ox, 335), start=210, end=340, fill=accent_rgb, width=12)
    elif shape == "grain":
        # Woven sack / bowl silhouette with golden grains
        draw.ellipse((165, 180, 475, 365), fill=(166, 124, 82))
        draw.ellipse((185, 165, 455, 315), fill=primary_rgb)
        for idx in range(60):
            ang = idx * 0.42
            rad = (idx % 12) * 9
            gx = int(320 + math.cos(ang) * rad * 1.1)
            gy = int(235 + math.sin(ang) * rad * 0.6)
            draw.ellipse((gx - 8, gy - 4, gx + 8, gy + 4), fill=accent_rgb)
    elif shape == "leafy":
        for cx, cy, rot in [(250, 240, -15), (330, 210, 0), (395, 250, 18)]:
            draw.ellipse((cx - 58, cy - 92, cx + 58, cy + 68), fill=primary_rgb)
            draw.line((cx, cy + 88, cx, cy - 70), fill=accent_rgb, width=5)
    else:
        draw.rounded_rectangle((170, 140, 470, 340), radius=48, fill=primary_rgb)
        draw.ellipse((215, 175, 340, 275), fill=accent_rgb)

    img = img.filter(ImageFilter.SMOOTH_MORE)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=88)

    key = f"public/products/{filename}"
    get_storage_backend().save_bytes(key, buf.getvalue())
    return f"/api/v1/storage/public/products/{filename}"


def seed_database(if_empty: bool = False) -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if if_empty:
            existing_users = db.scalar(select(func.count()).select_from(User)) or 0
            if existing_users > 0:
                print("CropCart database already seeded; skipping (--if-empty).")
                return

        existing_admin = db.scalar(select(User).where(User.email == "admin@cropcart.demo"))
        if existing_admin:
            print("Seed data already present; skipping duplicate seed.")
            return

        now = datetime.now(timezone.utc)
        demo_pw = hash_password("CropCart@2026")

        # 1. Platform Settings (0% commission & tax disabled in dev by default)
        db.add_all([
            PlatformSetting(
                key="commission_config",
                value_json={"percentage": 0.0, "fixed_fee": 0.0},
                description="Development default zero-commission configuration.",
            ),
            PlatformSetting(
                key="tax_config",
                value_json={"enabled": False, "rate_pct": 0.0, "label": "Configured Tax"},
                description="Tax calculation disabled until configured by admin.",
            ),
            PlatformSetting(
                key="delivery_config",
                value_json={"default_radius_km": 40, "max_delivery_fee": 250.0, "reservation_ttl_minutes": 15},
                description="Default delivery and stock reservation rules.",
            ),
        ])

        # 2. Categories (6 required categories)
        cat_specs = [
            ("Fruits", "fruits", "Seasonal orchard fruits harvested ripe", "Apple", 1),
            ("Vegetables", "vegetables", "Farm-fresh daily vegetables", "Carrot", 2),
            ("Grains", "grains", "Heirloom rice, wheat, and millets", "Wheat", 3),
            ("Pulses", "pulses", "Unpolished dals and legumes", "Sprout", 4),
            ("Spices", "spices", "Single-origin whole and ground spices", "Flame", 5),
            ("Other Agricultural Produce", "other-produce", "Honey, jaggery, cold-pressed oils & dairy", "Package", 6),
        ]
        cats = {}
        for name, slug, desc, icon, order_idx in cat_specs:
            c = Category(name=name, slug=slug, description=desc, icon_name=icon, sort_order=order_idx)
            db.add(c)
            db.flush()
            cats[slug] = c

        # 3. Single Administrator Account (configurable via env for staging/CI; never ship default creds in prod)
        admin_name = os.getenv("CROPCART_ADMIN_NAME", "Saksham Singh")
        admin_phone = os.getenv("CROPCART_ADMIN_PHONE", "+919900011122")
        admin_email = os.getenv("CROPCART_ADMIN_EMAIL", "admin@cropcart.demo")
        admin_pw_raw = os.getenv("CROPCART_ADMIN_PASSWORD", "CropCart@2026")
        if get_settings().ENVIRONMENT == "production" and admin_pw_raw == "CropCart@2026":
            raise RuntimeError("Set CROPCART_ADMIN_PASSWORD explicitly in production.")

        admin = User(
            full_name=admin_name,
            phone=admin_phone,
            email=admin_email,
            password_hash=hash_password(admin_pw_raw),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.flush()
        NotificationPreference(user_id=admin.id)

        # 4. 10 Farmers across India (9 verified + 1 pending)
        farmer_specs = [
            ("Ramesh Kulkarni", "+919811122334", "ramesh.farmer@cropcart.demo", "Pimpalgaon", "Nashik", "Maharashtra", "422209", "Sahyadri Vine & Harvest Farm", 12.5, "Drip Irrigation", ["Tomatoes", "Onions", "Grapes"], "verified", ["422209", "422001", "422002", "400001", "411001"], Decimal("40.00")),
            ("Lakshmi Devi Patel", "+919811122335", "lakshmi.farmer@cropcart.demo", "Sanwer", "Indore", "Madhya Pradesh", "453551", "Malwa Golden Harvest", 18.0, "Sprinkler + Borewell", ["Potatoes", "Wheat", "Moong Dal"], "verified", ["453551", "452001", "452010", "400001"], Decimal("45.00")),
            ("Gurpreet Singh Gill", "+919811122336", "gurpreet.farmer@cropcart.demo", "Jagraon", "Ludhiana", "Punjab", "142026", "Satluj Heritage Grains", 24.0, "Canal + Tubewell", ["Basmati Rice", "Sharbati Wheat"], "verified", ["142026", "141001", "110001"], Decimal("60.00")),
            ("Anitha Krishnan", "+919811122337", "anitha.farmer@cropcart.demo", "Kalpetta", "Wayanad", "Kerala", "673121", "Misty Hills Spice Collective", 8.5, "Rainfed + Drip", ["Black Pepper", "Turmeric", "Cardamom", "Nendran Banana"], "verified", ["673121", "682001", "560001", "400001"], Decimal("55.00")),
            ("Prakash Sawant", "+919811122338", "prakash.farmer@cropcart.demo", "Pawas", "Ratnagiri", "Maharashtra", "415616", "Konkan Alphonso Orchards", 15.0, "Natural Basin Drip", ["Alphonso Mangoes", "Kokum", "Cashews"], "verified", ["415616", "400001", "411001"], Decimal("50.00")),
            ("Meena Thakur", "+919811122339", "meena.farmer@cropcart.demo", "Kotgarh", "Shimla", "Himachal Pradesh", "171203", "Himalayan Mist Orchards", 9.0, "Snow-melt Gravity", ["Kinnaur Apples", "Pears", "Walnuts"], "verified", ["171203", "171001", "110001", "400001"], Decimal("65.00")),
            ("Srinivas Reddy", "+919811122340", "srinivas.farmer@cropcart.demo", "Tenali", "Guntur", "Andhra Pradesh", "522201", "Krishna Delta Spice Farm", 14.0, "Canal Irrigation", ["Guntur Chillies", "Turmeric", "Toor Dal"], "verified", ["522201", "500001", "560001"], Decimal("45.00")),
            ("Kavita Jadhav", "+919811122341", "kavita.farmer@cropcart.demo", "Junnar", "Pune", "Maharashtra", "410502", "Sahyadri Green Greens", 6.5, "Drip Irrigation", ["Spinach", "Okra", "Red Onions"], "verified", ["410502", "411001", "411004", "400001"], Decimal("35.00")),
            ("Muthuvel Pandian", "+919811122342", "muthu.farmer@cropcart.demo", "Vadipatti", "Madurai", "Tamil Nadu", "625218", "Vaigai Banana & Honey Farm", 11.0, "Drip Irrigation", ["Robusta Bananas", "Wild Forest Honey", "Palm Jaggery"], "verified", ["625218", "600001", "560001"], Decimal("40.00")),
            ("Sita Ram Verma", "+919811199887", "sita.pending@cropcart.demo", "Barabanki", "Barabanki", "Uttar Pradesh", "225001", "Gomti Organic Nursery (Pending Demo)", 5.0, "Drip Irrigation", ["Tomatoes", "Potatoes"], "pending", ["225001", "226001"], Decimal("35.00")),
        ]

        farmers = []
        for idx, (name, phone, email, village, dist, state, pin, farm_name, acres, irr, crops, ver_status, serv_pins, deliv_fee) in enumerate(farmer_specs):
            u = User(
                full_name=name,
                phone=phone,
                email=email,
                password_hash=demo_pw,
                role="farmer",
                is_active=True,
            )
            db.add(u)
            db.flush()
            db.add(NotificationPreference(user_id=u.id))

            fp = FarmerProfile(
                user_id=u.id,
                village=village,
                district=dist,
                state=state,
                pincode=pin,
                bio=f"Demo farmer profile from {village}, {dist}. Cultivating {', '.join(crops)} with direct farm-to-buyer grading.",
                products_cultivated=crops,
                years_experience=7 + idx,
                onboarding_completed=True,
                verification_status=ver_status,
                verification_notes="Verified during CropCart demo seed." if ver_status == "verified" else "Verification documents uploaded; awaiting admin review.",
                verified_at=now if ver_status == "verified" else None,
                verified_by=admin.id if ver_status == "verified" else None,
            )
            db.add(fp)
            db.flush()

            fm = Farm(
                farmer_id=fp.id,
                farm_name=farm_name,
                village=village,
                district=dist,
                state=state,
                pincode=pin,
                size_acres=Decimal(str(acres)),
                irrigation_type=irr,
                primary_crops=crops,
                description=f"{farm_name} supplies freshly harvested produce directly from {village}, {dist}.",
                delivery_available=True,
                pickup_available=True,
                serviceable_pincodes=serv_pins,
                delivery_radius_km=45,
                delivery_fee=deliv_fee,
                min_order_value=Decimal("100.00"),
                prep_time_hours=10,
            )
            db.add(fm)
            db.flush()

            # Sample verification doc record
            doc_bytes = b"%PDF-1.4\n%CropCart Demo Verification Placeholder Document\n"
            doc_key = f"private/verification/{fp.id}/demo_doc_{fp.id}.pdf"
            get_storage_backend().save_bytes(doc_key, doc_bytes)
            db.add(
                VerificationDocument(
                    farmer_id=fp.id,
                    doc_type="farmer_id_card",
                    file_key=doc_key,
                    original_filename=f"farmer_card_{fp.id}.pdf",
                    mime_type="application/pdf",
                    file_size=len(doc_bytes),
                    status="approved" if ver_status == "verified" else "pending",
                    reviewed_by=admin.id if ver_status == "verified" else None,
                    reviewed_at=now if ver_status == "verified" else None,
                )
            )
            farmers.append((u, fp, fm))

        # 5. Buyers (3 Consumers + 2 Business Buyers)
        buyer_specs = [
            ("Ananya Sharma", "+919820011223", "ananya.buyer@cropcart.demo", "consumer", None, None, "14 Gulmohar Residency, Bandra West", "Bandra", "Mumbai", "Mumbai Suburban", "Maharashtra", "400001"),
            ("Vikram Malhotra", "+919820011224", "vikram.buyer@cropcart.demo", "consumer", None, None, "22 Koregaon Park Lane 4", "Koregaon Park", "Pune", "Pune", "Maharashtra", "411001"),
            ("Deepa Nair", "+919820011225", "deepa.buyer@cropcart.demo", "consumer", None, None, "88 Indiranagar 100ft Rd", "Indiranagar", "Bengaluru", "Bengaluru Urban", "Karnataka", "560001"),
            ("Spice Garden Kitchen", "+919820044556", "spicegarden.b2b@cropcart.demo", "business", "Spice Garden Hospitality Pvt Ltd", "restaurant", "Plot 19 Lower Parel", "Lower Parel", "Mumbai", "Mumbai", "Maharashtra", "400001"),
            ("GreenBasket Retail Co.", "+919820044557", "greenbasket.b2b@cropcart.demo", "business", "GreenBasket Supermarkets", "grocery_store", "45 FC Road", "Shivajinagar", "Pune", "Pune", "Maharashtra", "411004"),
        ]
        buyers = []
        for full_name, phone, email, btype, biz_name, biz_cat, addr, area, city, dist, state, pin in buyer_specs:
            bu = User(
                full_name=full_name,
                phone=phone,
                email=email,
                password_hash=demo_pw,
                role="buyer",
                buyer_type=btype,
                is_active=True,
            )
            db.add(bu)
            db.flush()
            db.add(NotificationPreference(user_id=bu.id))
            db.add(Cart(user_id=bu.id))
            db.add(
                BuyerProfile(
                    user_id=bu.id,
                    default_address_line=addr,
                    village_or_area=area,
                    city=city,
                    district=dist,
                    state=state,
                    pincode=pin,
                    onboarding_completed=True,
                )
            )
            if btype == "business" and biz_name:
                db.add(
                    BusinessProfile(
                        user_id=bu.id,
                        business_name=biz_name,
                        business_type=biz_cat or "restaurant",
                        contact_person=full_name,
                        business_phone=phone,
                        business_email=email,
                        delivery_address=addr,
                        city=city,
                        district=dist,
                        state=state,
                        pincode=pin,
                        typical_monthly_volume="800 - 1500 kg / month",
                        verified_business=True,
                    )
                )
            buyers.append(bu)

        # 6. 22 Agricultural Products across 6 Categories with Generated Images
        product_specs = [
            (0, "vegetables", "Nashik Vine Tomatoes", "Vaishali Hybrid", "Plump, hand-picked red tomatoes harvested at peak firmness in Pimpalgaon.", Decimal("38.00"), "kg", Decimal("1.000"), Decimal("420.000"), True, Decimal("25.000"), Decimal("33.00"), "A", (215, 52, 43), (242, 128, 102), (249, 241, 232), "cluster"),
            (0, "vegetables", "Red Nashik Onions", "N-53 Rabi", "Cured, dry-skinned red onions with long shelf stability and sharp aroma.", Decimal("34.00"), "kg", Decimal("2.000"), Decimal("650.000"), True, Decimal("50.000"), Decimal("29.00"), "A", (156, 44, 72), (205, 110, 134), (247, 240, 242), "cluster"),
            (0, "fruits", "Thompson Seedless Grapes", "Nashik Export Grade", "Sweet crisp seedless green grapes harvested early morning.", Decimal("95.00"), "kg", Decimal("1.000"), Decimal("180.000"), False, None, None, "A", (118, 178, 72), (170, 218, 120), (242, 248, 238), "cluster"),
            (1, "vegetables", "Malwa Chipsona Potatoes", "Kufri Chipsona-1", "Low-sugar, thin-skinned Malwa potatoes ideal for home kitchens and hospitality.", Decimal("28.00"), "kg", Decimal("2.000"), Decimal("900.000"), True, Decimal("50.000"), Decimal("23.50"), "A", (196, 158, 104), (225, 195, 148), (248, 245, 236), "cluster"),
            (1, "grains", "MP Sharbati Wheat", "C-306 Heritage", "Stone-cleaned golden Sharbati wheat grains with high protein content.", Decimal("3400.00"), "quintal", Decimal("1.000"), Decimal("45.000"), True, Decimal("5.000"), Decimal("3200.00"), "A", (218, 176, 86), (242, 212, 134), (249, 245, 233), "grain"),
            (1, "pulses", "Unpolished Green Moong", "Malwa Desi", "Sun-dried whole green moong harvested from mineral-rich black cotton soil.", Decimal("115.00"), "kg", Decimal("1.000"), Decimal("240.000"), True, Decimal("25.000"), Decimal("104.00"), "A", (88, 138, 62), (144, 188, 108), (244, 248, 239), "grain"),
            (2, "grains", "Aged 1121 Basmati Rice", "Extra Long Grain", "12-month naturally aged aromatic Punjab Basmati rice.", Decimal("88.00"), "kg", Decimal("5.000"), Decimal("1200.000"), True, Decimal("50.000"), Decimal("79.00"), "A", (236, 229, 206), (250, 247, 236), (242, 239, 228), "grain"),
            (2, "grains", "Punjab Whole Wheat", "HD-2967", "Clean farm-sorted wheat directly from Jagraon mandi-free storage.", Decimal("32.00"), "kg", Decimal("5.000"), Decimal("1500.000"), True, Decimal("100.000"), Decimal("28.00"), "B", (209, 168, 92), (236, 202, 134), (248, 244, 234), "grain"),
            (3, "spices", "Wayanad Tellicherry Pepper", "TGSEB Bold", "Sun-dried bold black peppercorns with high piperine aroma.", Decimal("620.00"), "kg", Decimal("0.500"), Decimal("95.000"), True, Decimal("10.000"), Decimal("565.00"), "A", (54, 48, 44), (96, 88, 82), (245, 242, 238), "grain"),
            (3, "spices", "Alleppey Golden Turmeric", "High Curcumin Finger", "Whole dried turmeric fingers rich in natural curcumin.", Decimal("185.00"), "kg", Decimal("1.000"), Decimal("160.000"), True, Decimal("20.000"), Decimal("165.00"), "A", (218, 136, 24), (244, 178, 56), (250, 244, 232), "grain"),
            (3, "fruits", "Wayanad Nendran Bananas", "Traditional Kerala", "Firm golden Nendran cooking and dessert bananas.", Decimal("58.00"), "kg", Decimal("2.000"), Decimal("210.000"), False, None, None, "B", (232, 194, 58), (248, 224, 118), (249, 247, 235), "banana"),
            (4, "fruits", "Ratnagiri Alphonso Mangoes", "Hapus GI Belt", "Naturally grass-ripened Ratnagiri Alphonso mangoes, hand-graded.", Decimal("680.00"), "crate", Decimal("1.000"), Decimal("85.000"), True, Decimal("10.000"), Decimal("620.00"), "A", (236, 168, 36), (248, 208, 86), (251, 245, 230), "mango"),
            (4, "other-produce", "Konkan Whole Cashews", "W-240 Grade", "Crisp, lightly roasted Ratnagiri orchard cashews.", Decimal("840.00"), "kg", Decimal("0.500"), Decimal("75.000"), True, Decimal("10.000"), Decimal("780.00"), "A", (228, 208, 172), (245, 234, 212), (247, 244, 238), "grain"),
            (5, "fruits", "Kinnaur Royal Apples", "Crisp Mountain Grown", "High-altitude crunchy sweet apples from Kotgarh orchards.", Decimal("145.00"), "kg", Decimal("2.000"), Decimal("310.000"), True, Decimal("25.000"), Decimal("128.00"), "A", (196, 42, 46), (235, 112, 98), (249, 242, 240), "cluster"),
            (5, "fruits", "Himachal Bartlett Pears", "Early Orchard Pick", "Juicy mountain pears harvested fresh and packed in cushioned crates.", Decimal("110.00"), "kg", Decimal("2.000"), Decimal("140.000"), False, None, None, "B", (158, 192, 74), (206, 224, 126), (245, 248, 239), "cluster"),
            (6, "spices", "Guntur Sannam Chillies", "S4 Stemless", "Vibrant fiery red sun-dried Guntur chillies.", Decimal("240.00"), "kg", Decimal("1.000"), Decimal("280.000"), True, Decimal("25.000"), Decimal("215.00"), "A", (192, 32, 28), (228, 84, 62), (250, 241, 239), "cluster"),
            (6, "pulses", "Desi Toor Arhar Dal", "Unpolished Stone-Milled", "Protein-rich unpolished Guntur pigeon peas.", Decimal("142.00"), "kg", Decimal("2.000"), Decimal("360.000"), True, Decimal("50.000"), Decimal("130.00"), "A", (222, 178, 58), (242, 208, 108), (249, 246, 236), "grain"),
            (7, "vegetables", "Farm Fresh Spinach (Palak)", "Morning Cut Bunch", "Tender leafy spinach harvested before sunrise in Junnar.", Decimal("24.00"), "bunch", Decimal("2.000"), Decimal("190.000"), True, Decimal("30.000"), Decimal("19.00"), "A", (44, 134, 68), (92, 178, 108), (240, 248, 241), "leafy"),
            (7, "vegetables", "Tender Green Okra (Bhindi)", "Parbhani Kranti", "Crisp, young green okra sorted by size for retail and kitchens.", Decimal("44.00"), "kg", Decimal("1.000"), Decimal("220.000"), True, Decimal("25.000"), Decimal("38.00"), "A", (68, 146, 72), (122, 188, 114), (242, 248, 242), "leafy"),
            (7, "vegetables", "Junnar Desi Potatoes", "Fresh Harvest", "Earthy, firm potatoes suitable for curries and daily cooking.", Decimal("26.00"), "kg", Decimal("2.000"), Decimal("340.000"), True, Decimal("50.000"), Decimal("22.00"), "B", (184, 148, 98), (214, 184, 138), (247, 244, 237), "cluster"),
            (8, "fruits", "Madurai Robusta Bananas", "Sweet Table Bunch", "Naturally matured sweet Robusta bananas from Vaigai valley.", Decimal("46.00"), "kg", Decimal("2.000"), Decimal("260.000"), True, Decimal("30.000"), Decimal("40.00"), "A", (236, 202, 68), (250, 228, 128), (250, 247, 236), "banana"),
            (8, "other-produce", "Wild Forest Multiflora Honey", "Raw Unheated", "Raw, unfiltered wildflower honey harvested near Sirumalai hills.", Decimal("480.00"), "kg", Decimal("0.500"), Decimal("65.000"), False, None, None, "A", (204, 126, 26), (238, 174, 64), (250, 244, 234), "other"),
        ]

        created_products = []
        for idx, (f_idx, cat_slug, name, variety, desc, price, unit, min_qty, avail_qty, bulk, bulk_min, bulk_price, grade, c1, c2, bg, shape) in enumerate(product_specs):
            u, fp, fm = farmers[f_idx]
            img_url = _make_produce_image(f"seed_prod_{idx + 1}.jpg", c1, c2, bg, shape)
            p = Product(
                farmer_id=fp.id,
                farm_id=fm.id,
                category_id=cats[cat_slug].id,
                name=name,
                slug=f"{name.lower().replace(' ', '-')}-{idx + 1}",
                variety=variety,
                description=desc,
                price_per_unit=price,
                unit=unit,
                min_order_qty=min_qty,
                harvest_date=date.today() - timedelta(days=(idx % 4)),
                available_from=date.today(),
                location_label=f"{fm.village}, {fm.district}",
                district=fm.district,
                state=fm.state,
                pincode=fm.pincode,
                delivery_available=True,
                pickup_available=True,
                is_bulk_available=bulk,
                bulk_min_qty=bulk_min,
                bulk_price_per_unit=bulk_price,
                ai_grade=grade,
                farmer_confirmed_grade=grade,
                listing_status="active",
                views_count=35 + idx * 7,
                order_count=2 if idx < 8 else 1,
            )
            db.add(p)
            db.flush()

            db.add(
                ProductInventory(
                    product_id=p.id,
                    available_quantity=avail_qty,
                    reserved_quantity=Decimal("0.000"),
                    total_sold_quantity=Decimal("24.000") if idx < 6 else Decimal("8.000"),
                    low_stock_threshold=Decimal("15.000"),
                )
            )
            db.add(
                ProductImage(
                    product_id=p.id,
                    image_url=img_url,
                    alt_text=f"{name} from {fm.farm_name}",
                    is_primary=True,
                    sort_order=0,
                )
            )
            created_products.append(p)

        # Also add 1 pending moderation product from the unverified farmer so admin sees it immediately
        _, pending_fp, pending_fm = farmers[9]
        pend_img = _make_produce_image("seed_prod_pending.jpg", (210, 56, 44), (242, 134, 108), (249, 242, 235), "cluster")
        pend_prod = Product(
            farmer_id=pending_fp.id,
            farm_id=pending_fm.id,
            category_id=cats["vegetables"].id,
            name="Barabanki Heirloom Tomatoes",
            slug="barabanki-heirloom-tomatoes-pending",
            variety="Desi Local",
            description="Pending moderation demonstration listing awaiting verification review.",
            price_per_unit=Decimal("32.00"),
            unit="kg",
            min_order_qty=Decimal("2.000"),
            harvest_date=date.today(),
            location_label="Barabanki, Barabanki",
            district="Barabanki",
            state="Uttar Pradesh",
            pincode="225001",
            ai_grade="B",
            farmer_confirmed_grade="B",
            listing_status="pending_moderation",
        )
        db.add(pend_prod)
        db.flush()
        db.add(ProductInventory(product_id=pend_prod.id, available_quantity=Decimal("120.000")))
        db.add(ProductImage(product_id=pend_prod.id, image_url=pend_img, alt_text="Barabanki Tomatoes", is_primary=True))

        # 7. Sample Multi-Farmer Checkout Group + Orders + Payments + Verified Reviews
        consumer = buyers[0]  # Ananya Sharma
        biz_buyer = buyers[3]  # Spice Garden Kitchen

        # Completed multi-farmer checkout for Ananya (Farmer 0 Tomatoes + Farmer 7 Spinach)
        prod_a = created_products[0]  # Ramesh Tomatoes ₹38/kg
        prod_b = created_products[17]  # Kavita Spinach ₹24/bunch
        grp1 = CheckoutGroup(
            group_number="CC-GRP-DEMO-0001",
            buyer_id=consumer.id,
            subtotal=Decimal("310.00"),
            delivery_total=Decimal("75.00"),
            platform_fee_total=Decimal("0.00"),
            tax_total=Decimal("0.00"),
            grand_total=Decimal("385.00"),
            currency="INR",
            payment_status="paid",
            shipping_address={
                "recipient_name": consumer.full_name,
                "phone": consumer.phone,
                "address_line": "14 Gulmohar Residency, Bandra West",
                "city": "Mumbai",
                "district": "Mumbai Suburban",
                "state": "Maharashtra",
                "pincode": "400001",
            },
        )
        db.add(grp1)
        db.flush()

        ord1 = Order(
            order_number="CC-ORD-DEMO-1001",
            checkout_group_id=grp1.id,
            buyer_id=consumer.id,
            farmer_id=prod_a.farmer_id,
            farm_id=prod_a.farm_id,
            fulfilment_method="delivery",
            order_status="completed",
            payment_status="paid",
            subtotal=Decimal("190.00"),
            delivery_fee=Decimal("40.00"),
            total_amount=Decimal("230.00"),
            commission_amount=Decimal("0.00"),
            farmer_net_amount=Decimal("230.00"),
            shipping_address_snapshot=grp1.shipping_address,
            status_history=[
                {"status": "pending_acceptance", "timestamp": (now - timedelta(days=3)).isoformat(), "note": "Demo order created."},
                {"status": "accepted", "timestamp": (now - timedelta(days=2, hours=20)).isoformat(), "note": "Accepted by farmer."},
                {"status": "delivered", "timestamp": (now - timedelta(days=2)).isoformat(), "note": "Delivered to buyer."},
                {"status": "completed", "timestamp": (now - timedelta(days=2)).isoformat(), "note": "Completed by buyer."},
            ],
            accepted_at=now - timedelta(days=2, hours=20),
            delivered_at=now - timedelta(days=2),
            completed_at=now - timedelta(days=2),
        )
        db.add(ord1)
        db.flush()
        db.add(
            OrderItem(
                order_id=ord1.id,
                product_id=prod_a.id,
                product_name_snapshot=prod_a.name,
                variety_snapshot=prod_a.variety,
                unit_snapshot=prod_a.unit,
                grade_snapshot="A",
                farmer_name_snapshot=farmers[0][0].full_name,
                image_url_snapshot=prod_a.images[0].image_url,
                quantity=Decimal("5.000"),
                unit_price_snapshot=Decimal("38.00"),
                line_total=Decimal("190.00"),
            )
        )
        db.add(CommissionRecord(order_id=ord1.id, farmer_id=prod_a.farmer_id, gross_order_value=Decimal("190.00"), farmer_net_amount=Decimal("230.00")))
        db.add(DeliveryRecord(order_id=ord1.id, fulfilment_method="delivery", logistics_provider="farmer_managed", serviceable_pincode="400001", delivered_at=now - timedelta(days=2), tracking_note="Delivered fresh in crates."))
        db.add(FarmerPayout(farmer_id=prod_a.farmer_id, order_id=ord1.id, gross_amount=Decimal("230.00"), net_amount=Decimal("230.00"), status="demo_settled", is_simulated=True, reference_code="CC-PAYOUT-DEMO1", settled_at=now - timedelta(days=1)))
        farmers[0][1].completed_orders_count = 1
        farmers[0][1].rating_avg = Decimal("5.00")
        farmers[0][1].rating_count = 1

        ord2 = Order(
            order_number="CC-ORD-DEMO-1002",
            checkout_group_id=grp1.id,
            buyer_id=consumer.id,
            farmer_id=prod_b.farmer_id,
            farm_id=prod_b.farm_id,
            fulfilment_method="delivery",
            order_status="completed",
            payment_status="paid",
            subtotal=Decimal("120.00"),
            delivery_fee=Decimal("35.00"),
            total_amount=Decimal("155.00"),
            commission_amount=Decimal("0.00"),
            farmer_net_amount=Decimal("155.00"),
            shipping_address_snapshot=grp1.shipping_address,
            status_history=[{"status": "completed", "timestamp": (now - timedelta(days=1)).isoformat(), "note": "Completed demo order."}],
            completed_at=now - timedelta(days=1),
        )
        db.add(ord2)
        db.flush()
        db.add(
            OrderItem(
                order_id=ord2.id,
                product_id=prod_b.id,
                product_name_snapshot=prod_b.name,
                variety_snapshot=prod_b.variety,
                unit_snapshot=prod_b.unit,
                grade_snapshot="A",
                farmer_name_snapshot=farmers[7][0].full_name,
                image_url_snapshot=prod_b.images[0].image_url,
                quantity=Decimal("5.000"),
                unit_price_snapshot=Decimal("24.00"),
                line_total=Decimal("120.00"),
            )
        )
        db.add(CommissionRecord(order_id=ord2.id, farmer_id=prod_b.farmer_id, gross_order_value=Decimal("120.00"), farmer_net_amount=Decimal("155.00")))
        db.add(DeliveryRecord(order_id=ord2.id, fulfilment_method="delivery", logistics_provider="farmer_managed", serviceable_pincode="400001", delivered_at=now - timedelta(days=1)))
        db.add(FarmerPayout(farmer_id=prod_b.farmer_id, order_id=ord2.id, gross_amount=Decimal("155.00"), net_amount=Decimal("155.00"), status="pending", is_simulated=True, reference_code="CC-PAYOUT-DEMO2"))
        farmers[7][1].completed_orders_count = 1
        farmers[7][1].rating_avg = Decimal("4.00")
        farmers[7][1].rating_count = 1

        db.add(
            Payment(
                checkout_group_id=grp1.id,
                buyer_id=consumer.id,
                provider="demo_simulator",
                provider_order_id="demo_ord_seed_1",
                provider_payment_id="demo_pay_seed_1",
                amount=Decimal("385.00"),
                currency="INR",
                status="paid",
                is_simulated=True,
                method_label="Demo UPI Simulator",
                paid_at=now - timedelta(days=3),
            )
        )

        # Pending order for Farmer 0 (Ramesh) so Farmer Orders screen immediately shows an incoming action
        prod_onion = created_products[1]
        grp2 = CheckoutGroup(
            group_number="CC-GRP-DEMO-0002",
            buyer_id=biz_buyer.id,
            subtotal=Decimal("1450.00"),
            delivery_total=Decimal("40.00"),
            grand_total=Decimal("1490.00"),
            currency="INR",
            payment_status="paid",
            shipping_address={
                "recipient_name": biz_buyer.full_name,
                "phone": biz_buyer.phone,
                "address_line": "Plot 19 Lower Parel",
                "city": "Mumbai",
                "district": "Mumbai",
                "state": "Maharashtra",
                "pincode": "400001",
            },
        )
        db.add(grp2)
        db.flush()

        ord3 = Order(
            order_number="CC-ORD-DEMO-1003",
            checkout_group_id=grp2.id,
            buyer_id=biz_buyer.id,
            farmer_id=prod_onion.farmer_id,
            farm_id=prod_onion.farm_id,
            fulfilment_method="delivery",
            order_status="pending_acceptance",
            payment_status="paid",
            subtotal=Decimal("1450.00"),
            delivery_fee=Decimal("40.00"),
            total_amount=Decimal("1490.00"),
            commission_amount=Decimal("0.00"),
            farmer_net_amount=Decimal("1490.00"),
            shipping_address_snapshot=grp2.shipping_address,
            buyer_notes="Bulk hospitality kitchen order — pack in ventilated 25kg mesh sacks.",
            status_history=[{"status": "pending_acceptance", "timestamp": (now - timedelta(hours=3)).isoformat(), "note": "Demo bulk order awaiting farmer acceptance."}],
        )
        db.add(ord3)
        db.flush()
        db.add(
            OrderItem(
                order_id=ord3.id,
                product_id=prod_onion.id,
                product_name_snapshot=prod_onion.name,
                variety_snapshot=prod_onion.variety,
                unit_snapshot=prod_onion.unit,
                grade_snapshot="A",
                farmer_name_snapshot=farmers[0][0].full_name,
                image_url_snapshot=prod_onion.images[0].image_url,
                quantity=Decimal("50.000"),
                unit_price_snapshot=Decimal("29.00"),
                line_total=Decimal("1450.00"),
            )
        )
        db.add(CommissionRecord(order_id=ord3.id, farmer_id=prod_onion.farmer_id, gross_order_value=Decimal("1450.00"), farmer_net_amount=Decimal("1490.00")))
        db.add(DeliveryRecord(order_id=ord3.id, fulfilment_method="delivery", logistics_provider="farmer_managed", serviceable_pincode="400001"))
        db.add(
            Payment(
                checkout_group_id=grp2.id,
                buyer_id=biz_buyer.id,
                provider="demo_simulator",
                provider_order_id="demo_ord_seed_2",
                provider_payment_id="demo_pay_seed_2",
                amount=Decimal("1490.00"),
                currency="INR",
                status="paid",
                is_simulated=True,
                method_label="Demo UPI Simulator",
                paid_at=now - timedelta(hours=3),
            )
        )

        # Verified Purchase Reviews (strictly tied to completed demo orders, not fabricated testimonials)
        db.add_all([
            Review(
                order_id=ord1.id,
                product_id=prod_a.id,
                farmer_id=prod_a.farmer_id,
                buyer_id=consumer.id,
                rating=5,
                title="Firm, bright red tomatoes (Demo Review)",
                comment="Arrived packed cleanly in a crate with zero bruising. Sample verified-purchase review.",
                is_verified_purchase=True,
            ),
            Review(
                order_id=ord2.id,
                product_id=prod_b.id,
                farmer_id=prod_b.farmer_id,
                buyer_id=consumer.id,
                rating=4,
                title="Fresh morning greens (Demo Review)",
                comment="Crisp leaves and prompt delivery. Sample verified-purchase review.",
                is_verified_purchase=True,
            ),
        ])

        # Sample Conversation & Message
        conv = Conversation(
            buyer_id=consumer.id,
            farmer_user_id=farmers[0][0].id,
            product_id=prod_a.id,
            subject="Enquiry: Harvest freshness for Nashik Vine Tomatoes",
            last_message_at=now - timedelta(hours=5),
        )
        db.add(conv)
        db.flush()
        db.add_all([
            Message(conversation_id=conv.id, sender_id=consumer.id, body="Namaste Ramesh ji, are tomorrow's tomatoes picked early morning?", is_read=True),
            Message(conversation_id=conv.id, sender_id=farmers[0][0].id, body="Yes! We harvest between 5:30 AM and 7:30 AM and dispatch same day.", is_read=False),
        ])

        # Sample Support Ticket
        db.add(
            SupportTicket(
                ticket_number="CC-TKT-DEMO101",
                user_id=consumer.id,
                order_id=ord1.id,
                category="delivery_question",
                subject="Sample Ticket: Confirm crate return process",
                description="Demonstration support ticket checking whether reusable plastic crates are collected on next delivery.",
                status="open",
            )
        )

        # Sample Notifications
        db.add_all([
            Notification(
                user_id=farmers[0][0].id,
                type="new_order",
                title="New bulk order CC-ORD-DEMO-1003",
                message="Spice Garden Kitchen placed a 50 kg order for Red Nashik Onions (₹1,490.00).",
                link_url="/farmer/orders",
            ),
            Notification(
                user_id=consumer.id,
                type="order_completed",
                title="Order CC-ORD-DEMO-1001 completed",
                message="Thank you for buying directly from Sahyadri Vine & Harvest Farm.",
                link_url="/buyer/orders",
            ),
        ])

        # Sample AI Demo Records
        db.add(
            QualityAssessment(
                product_id=prod_a.id,
                farmer_id=prod_a.farmer_id,
                crop_type="Tomatoes",
                image_url=prod_a.images[0].image_url,
                suggested_grade="A",
                farmer_confirmed_grade="A",
                visual_observations=["Uniform deep red coloration across skin", "Low surface blemish ratio (<8%)"],
                detected_defects=[],
                confidence_score=Decimal("0.780"),
                model_version="cropcart-cv-proto-v1",
                assessment_mode="prototype_cv_heuristic",
                disclaimer="Prototype CV Heuristic Notice: Visual surface score only; cannot determine pesticide residue or internal condition.",
            )
        )
        db.add(
            PricingRecommendation(
                product_id=prod_a.id,
                farmer_id=prod_a.farmer_id,
                crop_name="Tomatoes",
                grade="A",
                unit="kg",
                district="Nashik",
                state="Maharashtra",
                suggested_min_price=Decimal("33.00"),
                suggested_regular_price=Decimal("38.00"),
                suggested_premium_price=Decimal("43.50"),
                reasoning="Demo pricing estimate based on regional Grade A listings.",
                data_source="CropCart demonstration seed estimate (live mandi feed not connected).",
                data_freshness="Seed snapshot",
                reliability_indicator="medium",
                sample_count=3,
            )
        )
        db.add(
            DemandForecast(
                category_id=cats["vegetables"].id,
                crop_name="Tomatoes",
                district="Nashik",
                state="Maharashtra",
                forecast_period="next_14_days",
                trend_direction="rising",
                predicted_demand_index=Decimal("78.50"),
                historical_order_count=3,
                shortage_risk="low",
                is_demo_estimate=True,
                methodology_note="Demonstration forecast generated from initial seeded orders.",
            )
        )

        db.commit()
        print("CropCart demonstration database seeded successfully!")
        print("Created: 10 farmers, 22+ products, 5 buyers (3 consumer + 2 business), 1 admin, orders, payments, reviews & AI demo data.")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed CropCart demonstration database")
    parser.add_argument("--if-empty", action="store_true", help="Only seed if users table is empty")
    args = parser.parse_args()
    seed_database(if_empty=args.if_empty)
