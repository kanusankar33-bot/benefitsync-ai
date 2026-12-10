from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config import settings
from app.core.rate_limit import api_rate_limiter

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="AI-Powered Employee Benefits Data Validation & Reconciliation SaaS API",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_and_rate_limit(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    if not request.url.path.startswith("/api/v1/public/health"):
        api_rate_limiter.check(f"api:{client_ip}")
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


app.include_router(api_router)


@app.get("/")
def root():
    return {"name": settings.APP_NAME, "status": "running", "docs": "/api/docs"}
