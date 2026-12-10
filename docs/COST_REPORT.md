# BenefitSync AI — Monthly Operating Cost Report (MVP Budget: $50/mo)

All architecture decisions strictly respect the initial **$50/month** startup infrastructure budget by prioritizing open-source components, zero-cost deterministic validation, and free/low-cost cloud tiers.

## Estimated Monthly Infrastructure Cost (Initial Launch: 0–10 Agencies)

| Component | Recommended Service / Tier | Monthly Cost | Notes |
|---|---|---|---|
| **DNS, CDN & WAF** | Cloudflare Free Plan | **$0.00** | Free SSL/TLS, DDoS protection, DNS |
| **Frontend Hosting (Next.js)** | Vercel Hobby / Cloudflare Pages | **$0.00** | Free tier for MVP; upgrade to Pro ($20) after revenue |
| **Backend API (FastAPI)** | Render Starter or Railway Hobby | **$7.00** | 512MB–1GB RAM container for FastAPI + pandas |
| **PostgreSQL 16 Database** | Neon Free / Supabase Free / Railway Postgres | **$0.00 – $5.00** | Free tier supports 500MB+ (~100k+ employee records) |
| **Object Storage (Uploads)** | Cloudflare R2 Free Tier (10 GB/mo) | **$0.00** | Zero egress fees; 10GB free storage |
| **Deterministic Validation** | Built-in Python Engine | **$0.00** | Zero paid AI API calls for structured validation |
| **BenefitSync AI Assistant** | Built-in Deterministic Mode (Default) | **$0.00** | Optional OpenAI `gpt-4o-mini` (<$2/mo if enabled) |
| **Transactional Email** | Resend Free Tier (3,000 emails/mo) | **$0.00** | Free tier covers early onboarding & alerts |
| **Payments** | Stripe Standard | **$0.00 fixed** | 2.9% + $0.30 per successful paid subscription |
| **Version Control & CI/CD** | GitHub Free | **$0.00** | Automated pytest & build checks |

### Total Estimated MVP Monthly Cost: **$7.00 – $12.00 / month**
*(Well below the $50.00 authorized budget; $38+ headroom preserved.)*

## Revenue Break-Even
- **1 Starter customer ($99/mo)** covers infrastructure **8x over**.
- **51 Professional-equivalent subscriptions ($199/mo)** = **$10,149 MRR** (~$121,788 ARR), at which point total cloud infrastructure scales cleanly to ~$120–$200/month (<2% of revenue).
