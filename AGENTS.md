# CROPCART — Project Engineering Rules & Architecture (`AGENTS.md`)

> **"Fresh from Farms. Direct to You."** — *Empowering Farmers. Connecting Communities.*

## 1. Product Identity & Branding
- **Official Product Name**: `CROPCART` / **Brand Display**: `CropCart` / **Technical ID**: `cropcart`
- **Market**: India (`INR` / `₹`, `Asia/Kolkata`, units `kg`, `quintal`, `tonne`, Indian PIN codes & `+91` phone support).
- Never use generic emojis as permanent brand marks; use the custom CropCart SVG components (`CropCartLogo`, `CropCartMark`).
- Keep all customer-facing copy honest: clearly label demonstration payments, demonstration payouts, prototype CV heuristics, and database-derived estimates.

## 2. Core Architecture
- **Monorepo Layout**:
  - `backend/`: FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, modular services (`auth`, `marketplace`, `cart_checkout`, `orders`, `payments`, `ai`, `admin`, `storage`, `notifications`).
  - `frontend/`: React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, React Hook Form + Zod, Recharts, Lucide icons, PWA manifest & service worker.
  - `docs/`: Architecture, API notes, deployment guide, limitations & roadmap.
  - `scripts/`: Database seeding & utility scripts.
  - `tests/`: Backend Pytest integration/security suites & Playwright E2E/responsive tests.
- **Database**: Primary PostgreSQL (`DATABASE_URL=postgresql+psycopg://...`). Automatic SQLite fallback (`sqlite:///./data/cropcart.db`) in local development when PostgreSQL is unavailable.

## 3. Mandatory Security Rules
- **Backend RBAC & Ownership**: Every protected route enforces server-side role checks and object-level ownership. Never rely on hidden frontend buttons.
- **Passwords & Sessions**: Hash passwords with `bcrypt`. Issue JWT access/refresh tokens via HttpOnly cookies (`SameSite=Lax`, `Secure` in production) plus CSRF token verification (`X-CSRF-Token` matching `cropcart_csrf_token` cookie on mutating requests using cookie auth). Bearer token header supported for API clients/testing.
- **No Sensitive Leakage**: Never store card numbers/CVVs. Never expose private phone numbers or private verification/dispute files publicly. Serve private documents solely via authorized API endpoints.
- **Rate Limiting & Idempotency**: Apply request rate limiting on auth/checkout endpoints and support `Idempotency-Key` on checkout and payment recording.
- **Money & Quantities**: Always use `Decimal` (`Numeric(12, 2)` for money, `Numeric(12, 3)` for quantities). Store timestamps in UTC and display in `Asia/Kolkata`.
- **Audit Logging**: Log verification decisions, account suspensions, product moderation, refunds, dispute resolutions, commission/settings edits, and account deletions.

## 4. Business Integrity & AI Honesty Rules
- **Inventory Consistency**: Multi-farmer checkout creates one `CheckoutGroup` and separate farmer `Order` records inside a database transaction using atomic `available_quantity >= qty` checks (`with_for_update()` on Postgres), preventing negative inventory and preserving immutable `OrderItem` price/product snapshots.
- **Unit Comparison**: Never compare prices across mismatched units (e.g., `kg` vs `quintal`) without explicit unit normalization or separate unit grouping.
- **Certifications**: Never render unverified organic/certification claims as verified badges.
- **AI Transparency**: Distinguish trained models vs `prototype_cv_heuristic` vs rule/database estimates vs insufficient data. Never fabricate live mandi prices, historical orders, or food-safety claims.

## 5. Design System Tokens
- Primary: `#1E5B42` (Deep forest green)
- Secondary: `#66A878` (Fresh leaf green)
- Accent: `#E9BE58` (Soft warm yellow)
- Background: `#F7F8F4` (Warm neutral white)
- Surface: `#FFFFFF`
- Text Primary: `#202A24` | Text Secondary: `#6F7A72`
- Typography: `Manrope` (headings/brand) & `Inter` (UI/body/tabular numbers)
- Mobile-first (`>= 44×44px` touch targets), complete loading/empty/error/success states, WCAG 2.2 AA contrast & keyboard focusability.
