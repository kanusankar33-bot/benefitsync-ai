# BenefitSync AI — Deployment Guide

## Option 1: Docker Compose (Single VM / Staging)
```bash
cp .env.example .env
# Edit .env with strong JWT_SECRET_KEY, FIELD_ENCRYPTION_KEY, and Stripe keys
docker compose up -d --build
docker compose exec backend alembic upgrade head
```

## Option 2: Low-Cost Managed Cloud ($7–$12/month)
1. **Database:** Provision PostgreSQL 16 on Neon or Supabase Free Tier. Copy `DATABASE_URL`.
2. **Backend (FastAPI):** Deploy `/backend` to Render or Railway using `backend/Dockerfile`. Set environment variables from `.env.example` and run `alembic upgrade head` as release command.
3. **Frontend (Next.js):** Deploy `/frontend` to Vercel Hobby or Cloudflare Pages. Set `NEXT_PUBLIC_API_URL=https://api.yourdomain.com/api/v1`.
4. **DNS & TLS:** Point your domain to Cloudflare (Free Plan) with Full (Strict) SSL and WAF enabled.
5. **Stripe Webhooks:** Register `https://api.yourdomain.com/api/v1/billing/webhook` in Stripe Dashboard for `checkout.session.completed`, `invoice.payment_failed`, `customer.subscription.updated`, and `customer.subscription.deleted`.
