# CROPCART — System Architecture

## Overview
CropCart is a full-stack, mobile-first agricultural marketplace connecting Indian farmers directly with individual consumers and business buyers (restaurants, grocery stores, retailers, bulk purchasers).

## Monorepo Structure
- `frontend/`: React 18 + TypeScript + Vite + Tailwind CSS PWA.
- `backend/`: FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic REST backend.
- `scripts/`: Database seeding (`seed_db.py`) and maintenance helpers.
- `tests/`: Pytest API/security/concurrency test suite and Playwright E2E/responsive suite.
- `docs/`: Architecture, deployment, and product roadmap documentation.

## Core Design Patterns
1. **Multi-Farmer Cart & Split Order Architecture**:
   - Buyers maintain a single unified cart containing products from multiple farmers.
   - Checkout creates one `CheckoutGroup` (parent payment/checkout reference) and splits items by `(farmer_id, farm_id)` into individual seller `Order` records.
   - Farmers see only their own `Order` records; buyers see both their grouped checkout summary and per-farmer order tracking timelines.
2. **Transaction-Safe Inventory & Reservations**:
   - Checkout acquires atomic conditional updates (`available_quantity >= qty`) and records time-bounded `InventoryReservation` entries (default 15 minutes for unpaid checkout groups).
   - Expired unpaid reservations automatically release reserved quantity back to `available_quantity` prior to stock queries and checkout checks.
   - Order cancellations/rejections restore stock when eligible and emit audit + notification records.
3. **Immutable Historical Snapshots**:
   - `OrderItem` stores `product_name_snapshot`, `variety_snapshot`, `unit_snapshot`, `grade_snapshot`, `farmer_name_snapshot`, `image_url_snapshot`, and `unit_price_snapshot` at checkout time so future catalog edits never alter past receipts or financial ledgers.
4. **Decimal-Safe Monetary Pipeline**:
   - All prices, fees, delivery charges, taxes, commissions, refunds, and payouts use SQL `Numeric(12, 2)` and Python `Decimal` rounded with `ROUND_HALF_UP`.
   - Development defaults to `0%` commission and `0` tax unless configured by an administrator in `platform_settings`.
5. **Security & Isolation**:
   - `bcrypt` password hashing, JWT access/refresh tokens in `HttpOnly` cookies (with Bearer fallback), CSRF double-submit protection (`X-CSRF-Token`), strict server-side RBAC, object-level ownership checks, private document storage behind authenticated download endpoints, IP/route rate limiting, and `Idempotency-Key` protection on checkout & payment endpoints.
6. **Honest, Replaceable AI Modules**:
   - Quality Assessment: Pillow-based visual image analysis (`prototype_cv_heuristic`) clearly distinguished from trained deep CV models and accompanied by food-safety disclaimers.
   - Smart Pricing: Database-driven price band estimator (`min` / `regular` / `premium`) citing sample size and freshness without fabricated live mandi feeds.
   - Demand Forecasting: Aggregates real platform `Order` and `ProductInventory` records, labeling sparse datasets as demonstration estimates.
   - Farmer-Buyer Matching: Explainable scoring across proximity (PIN/district/state), serviceability, grade, price, verification, and verified ratings.
   - AI Assistant: Pluggable `LLMProvider` interface with OpenAI adapter and deterministic, permission-scoped database lookup fallback.
