from fastapi import APIRouter

from app.api import (
    admin,
    assistant,
    auth,
    automation,
    benefits,
    billing,
    dashboard,
    employees,
    employers,
    imports,
    organizations,
    public,
    reconciliation,
    reports,
    validation,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(public.router)
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(employers.router)
api_router.include_router(employees.router)
api_router.include_router(benefits.router)
api_router.include_router(imports.router)
api_router.include_router(validation.router)
api_router.include_router(reconciliation.router)
api_router.include_router(reports.router)
api_router.include_router(dashboard.router)
api_router.include_router(assistant.router)
api_router.include_router(billing.router)
api_router.include_router(automation.router)
api_router.include_router(admin.router)
