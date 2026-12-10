# BenefitSync AI — Normalized PostgreSQL Database Schema

All 26 tables use UUID primary keys and enforce multi-tenant ownership via `organization_id` foreign keys with cascading deletes and composite lookup indexes.

## Table Groups

### 1. Identity & Multi-Tenant Organizations
- `organizations` — Tenant workspaces, AI toggle, data retention policy, onboarding status
- `users` — Credentials (`bcrypt`), email verification, password reset tokens, encrypted TOTP MFA secret, `is_super_admin`
- `organization_members` — Many-to-many join with RBAC `role` (`agency_owner`, `agency_admin`, `benefits_manager`, `data_analyst`, `read_only`)
- `roles`, `permissions`, `team_invitations`

### 2. Employer Groups, Census & Benefits
- `employer_groups` — Client employers with encrypted `tax_id_encrypted`, masked `tax_id_last4`, renewal date, assigned admins
- `employees` — Full census fields + composite indexes on `(organization_id, employer_group_id, employee_code)`, `work_email`, and `(last_name, first_name, date_of_birth)`
- `dependents` — Linked to `employees` and `employer_groups`
- `carriers`, `benefit_plans`, `benefit_enrollments` — Supports all 16 benefit categories

### 3. Imports & Column Mapping
- `imports` — Tracks 9-step wizard state (`uploaded`, `mapped`, `validated`, `approved`, `failed`), version history, row/error counts
- `import_files` — SHA-256 hash, size, scan status, stored filename
- `import_column_mappings` — Reusable employer/vendor column mapping templates

### 4. Deterministic Validation & Reconciliation
- `validation_rules` — 15 built-in system rules (`VAL-001`..`VAL-015`) + org-specific overrides and custom rules
- `validation_results` — Row-level traceable findings with severity, observed value, recommended correction, and resolution audit
- `reconciliation_jobs` — Cross-file reconciliation summary metrics
- `reconciliation_results` — Traceable discrepancies with match strategy (`employee_id`, `external_id`, `email`, `name_dob`), confidence score, source file references, and `manual_review` queue state

### 5. Billing, Automation & Platform Operations
- `subscriptions`, `subscription_usage`, `billing_invoices` — Stripe sync and backend quota enforcement
- `sftp_connections`, `data_connectors` — Encrypted SFTP + central integration layer for Payroll, HRIS, Carriers, and Enrollment systems
- `scheduled_jobs`, `notifications`, `audit_logs`, `support_tickets`, `feature_flags`, `leads`
