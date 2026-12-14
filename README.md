# CropCart — Fresh from Farms. Direct to You.

> **Empowering Farmers. Connecting Communities.**

CropCart is a full-stack, mobile-first Indian agricultural marketplace connecting farmers directly with individual consumers, restaurants, retailers, and bulk purchasers.

## Key Capabilities
- **Multi-Role Portals**: Independent experiences for **Farmers**, **Individual Consumers & Business Buyers**, and **Administrators** with strict server-side RBAC.
- **Multi-Farmer Cart & Split Orders**: Buyers shop from multiple farms in a single checkout (`CheckoutGroup`) while generating independent seller `Order` pipelines with atomic stock reservation & immutable purchase snapshots.
- **Simulated Demo Payments & Modular Gateway**: Built-in `demo_simulator` payment & refund flows (explicitly labelled as simulated with zero real transfers) alongside a Razorpay gateway + HMAC webhook interface.
- **Honest, Database-Grounded AI Services**:
  - Prototype Produce Visual Quality Grader (`cropcart-cv-proto-v1` Pillow heuristic with food-safety disclaimers and manual farmer confirmation).
  - Smart Pricing Engine (min/regular/premium INR bands derived from comparable platform listings and orders).
  - Demand & Shortage Forecasting grounded in genuine platform order history.
  - Explainable Farmer-Buyer Matching & Role-Scoped AI Assistant (OpenAI adapter + deterministic DB lookup fallback).
- **Security & Privacy**: `bcrypt` password hashing, JWT `HttpOnly` cookies + CSRF token verification, private document storage behind authorized endpoints, rate limiting, `Idempotency-Key` support, and audit logging.
- **PWA & Indian Localization**: INR (`₹`) currency formatting, `Asia/Kolkata` (IST) timestamps, `+91` phone & 6-digit PIN code validation, installable PWA manifest & offline fallback.

---

## Project Structure
```
cropcart/
├── backend/       # FastAPI, SQLAlchemy 2.0, Alembic, services, AI engines
├── frontend/      # React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, PWA
├── scripts/       # Database seeding (seed_db.py)
├── tests/         # Pytest API/security/concurrency tests & Playwright E2E/responsive tests
├── docs/          # Architecture, deployment, and known limitations
└── docker-compose.yml
```

---

## Quick Start (Local Development — SQLite Fallback)

### 1. Backend
```bash
cd backend
python3 -m pip install -r requirements.txt
alembic upgrade head
python3 ../scripts/seed_db.py --if-empty
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
API docs available at `http://localhost:8000/docs`.

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## PostgreSQL & Docker Startup
```bash
cp .env.example .env
# Update SECRET_KEY and DB credentials in .env
docker compose up -d --build
```
In production (`ENVIRONMENT=production`), **do not** run demo seed credentials; configure a dedicated admin account and rotate `SECRET_KEY`.

---

## Development Demo Accounts (Password: `CropCart@2026`)
> **Note**: These accounts exist strictly for local development & testing.

| Role | Email | Mobile | Notes |
| --- | --- | --- | --- |
| **Farmer (Verified)** | `ramesh.farmer@cropcart.demo` | `+919811122334` | Sahyadri Vine & Harvest Farm (Nashik) |
| **Farmer (Pending)** | `sita.pending@cropcart.demo` | `+919811199887` | Pending verification queue sample |
| **Consumer Buyer** | `ananya.buyer@cropcart.demo` | `+919820011223` | Individual consumer (Mumbai) |
| **Business Buyer** | `spicegarden.b2b@cropcart.demo` | `+919820044556` | Restaurant / Bulk buyer |
| **Administrator (Sole Admin)** | `Saksham Singh` (`CROPCART_ADMIN_EMAIL` / dev default `admin@cropcart.demo`) | Configured via env / local DB | Sole admin account for verification, moderation & ledger access |

---

## Running Tests
### Backend Pytest Suite
```bash
python3 -m pytest tests/backend -v
```
### Frontend Unit Tests & Build
```bash
cd frontend
npm test
npm run build
```

See [docs/architecture.md](docs/architecture.md), [docs/deployment.md](docs/deployment.md), and [docs/limitations_and_roadmap.md](docs/limitations_and_roadmap.md) for further details.
