# BenefitSync AI — Security & Pre-Production Compliance Checklist

> [!IMPORTANT]
> BenefitSync AI is designed with security and privacy controls suitable for organizations handling regulated benefits data. **Do not claim HIPAA compliance or certification** without an independent assessment and executed Business Associate Agreements (BAAs) with customers and applicable infrastructure sub-processors.

## 1. Encryption & Secrets Management
- [x] Passwords hashed with `bcrypt` (12 rounds)
- [x] Sensitive database fields (`tax_id_encrypted`, `password_encrypted`, `private_key_encrypted`, `mfa_secret_encrypted`) encrypted at rest using Fernet (AES-128-CBC + HMAC-SHA256)
- [x] SFTP credentials never returned in plain text after saving
- [ ] **Production Required:** Set strong, unique `JWT_SECRET_KEY` and `FIELD_ENCRYPTION_KEY` in production secrets manager (never reuse dev defaults)
- [ ] **Production Required:** Terminate TLS 1.2+ via Cloudflare / reverse proxy with HSTS enabled

## 2. Multi-Tenant Isolation & Access Control
- [x] Every organization-owned table enforces `organization_id` scoping on all queries and mutations
- [x] Automated cross-tenant isolation test verified (`test_multi_tenant_isolation`)
- [x] 6-role RBAC matrix enforced on backend dependencies (`require_permission`, `require_super_admin`)
- [x] Optional TOTP Multi-Factor Authentication (`pyotp`) implemented and tested

## 3. Untrusted File Upload Hardening
- [x] Strict file extension allowlist (`.csv`, `.xlsx`, `.xls`)
- [x] Maximum file size enforcement (`MAX_UPLOAD_SIZE_MB=25`)
- [x] Binary executable magic-byte rejection (`MZ`, `ELF`, `#!`) and XLSX ZIP header verification
- [x] CSV/Excel formula injection defanging (`=`, `+`, `-`, `@`)
- [ ] **Production Recommended:** Integrate ClamAV sidecar for deep malware scanning if onboarding high-volume enterprise attachments

## 4. Privacy, Audit Logging & AI Governance
- [x] PII-safe audit log service automatically redacts `first_name`, `last_name`, `date_of_birth`, `ssn`, `tax_id`, `password`, `salary`
- [x] Deterministic validation engine never relies on an LLM for eligibility or validity decisions
- [x] BenefitSync AI Assistant can be toggled off per organization and transmits only anonymized summary counts when `OPENAI_API_KEY` is configured
- [x] Super Admin analytics expose only aggregated tenant counts and revenue metrics—never employee-level PII

## 5. External Credentials Required Before Production Launch
1. **Stripe (`STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_*`):** Obtain from [Stripe Dashboard](https://dashboard.stripe.com/apikeys).
2. **SMTP Email (`SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`):** Obtain from Resend, Postmark, or Amazon SES.
3. **Optional AI (`OPENAI_API_KEY`):** Leave blank to run the built-in zero-cost deterministic assistant.
4. **HIPAA / BAA Assessment:** Evaluate customer PHI scope and execute BAAs with hosting/database providers before ingesting live PHI.
