from typing import Dict, Set

ROLE_PLATFORM_SUPER_ADMIN = "platform_super_admin"
ROLE_AGENCY_OWNER = "agency_owner"
ROLE_AGENCY_ADMIN = "agency_admin"
ROLE_BENEFITS_MANAGER = "benefits_manager"
ROLE_DATA_ANALYST = "data_analyst"
ROLE_READ_ONLY = "read_only"

ALL_ROLES = [
    ROLE_PLATFORM_SUPER_ADMIN,
    ROLE_AGENCY_OWNER,
    ROLE_AGENCY_ADMIN,
    ROLE_BENEFITS_MANAGER,
    ROLE_DATA_ANALYST,
    ROLE_READ_ONLY,
]

ORG_ROLES = [
    ROLE_AGENCY_OWNER,
    ROLE_AGENCY_ADMIN,
    ROLE_BENEFITS_MANAGER,
    ROLE_DATA_ANALYST,
    ROLE_READ_ONLY,
]

ROLE_PERMISSIONS: Dict[str, Set[str]] = {
    ROLE_PLATFORM_SUPER_ADMIN: {
        "*",
        "admin:access",
        "org:manage",
        "team:manage",
        "billing:manage",
        "employers:read",
        "employers:write",
        "employees:read",
        "employees:write",
        "benefits:read",
        "benefits:write",
        "imports:read",
        "imports:write",
        "validation:read",
        "validation:write",
        "validation:rules",
        "reconciliation:read",
        "reconciliation:write",
        "reports:read",
        "reports:export",
        "automation:read",
        "automation:write",
        "audit:read",
    },
    ROLE_AGENCY_OWNER: {
        "org:manage",
        "team:manage",
        "billing:manage",
        "employers:read",
        "employers:write",
        "employees:read",
        "employees:write",
        "benefits:read",
        "benefits:write",
        "imports:read",
        "imports:write",
        "validation:read",
        "validation:write",
        "validation:rules",
        "reconciliation:read",
        "reconciliation:write",
        "reports:read",
        "reports:export",
        "automation:read",
        "automation:write",
        "audit:read",
    },
    ROLE_AGENCY_ADMIN: {
        "org:manage",
        "team:manage",
        "billing:read",
        "employers:read",
        "employers:write",
        "employees:read",
        "employees:write",
        "benefits:read",
        "benefits:write",
        "imports:read",
        "imports:write",
        "validation:read",
        "validation:write",
        "validation:rules",
        "reconciliation:read",
        "reconciliation:write",
        "reports:read",
        "reports:export",
        "automation:read",
        "automation:write",
        "audit:read",
    },
    ROLE_BENEFITS_MANAGER: {
        "employers:read",
        "employers:write",
        "employees:read",
        "employees:write",
        "benefits:read",
        "benefits:write",
        "imports:read",
        "imports:write",
        "validation:read",
        "validation:write",
        "reconciliation:read",
        "reconciliation:write",
        "reports:read",
        "reports:export",
        "automation:read",
    },
    ROLE_DATA_ANALYST: {
        "employers:read",
        "employees:read",
        "benefits:read",
        "imports:read",
        "imports:write",
        "validation:read",
        "validation:write",
        "reconciliation:read",
        "reconciliation:write",
        "reports:read",
        "reports:export",
    },
    ROLE_READ_ONLY: {
        "employers:read",
        "employees:read",
        "benefits:read",
        "imports:read",
        "validation:read",
        "reconciliation:read",
        "reports:read",
    },
}


def has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or permission in perms
