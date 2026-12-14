# CROPCART — Deployment Guide

## 1. Local Development (SQLite Fallback)
No external database server is required for local development:

### Backend
```bash
cd backend
python3 -m pip install -r requirements.txt
alembic upgrade head
python3 ../scripts/seed_db.py --if-empty
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. API requests to `/api/v1/*` proxy automatically to `http://localhost:8000`.

## 2. Docker + PostgreSQL Deployment
1. Copy `.env.example` to `.env` and set strong production secrets:
   - `ENVIRONMENT=production`
   - `SECRET_KEY` (32+ random characters)
   - `COOKIE_SECURE=true` (when served over HTTPS)
   - `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
   - `ALLOWED_ORIGINS=https://your-domain.com`
2. Build and launch:
   ```bash
   docker compose up -d --build
   ```
3. Run Alembic migrations (automatically executed by `docker-compose.yml` entrypoint).
4. **Important**: In production, do NOT seed demo accounts or expose development credentials. Create the initial administrator via a secure one-off CLI script or environment bootstrap and rotate immediately.

## 3. Optional External Integrations
- **PostgreSQL**: Set `DATABASE_URL=postgresql+psycopg://user:pass@host:5432/cropcart`.
- **S3 Storage**: Set `STORAGE_BACKEND=s3`, `S3_BUCKET_NAME`, `S3_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`.
- **Razorpay**: Set `PAYMENT_PROVIDER=razorpay`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`.
- **OpenAI LLM Assistant**: Set `OPENAI_API_KEY` and `OPENAI_MODEL`.
- **SMTP / SMS**: Configure `SMTP_*` and `SMS_PROVIDER_API_KEY`.
