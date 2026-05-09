from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.api.v1.endpoints import coverage, digital_twin, scenario_intelligence
from app.core.config import settings
from app.core.errors import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.security import get_password_hash
from app.db.session import AsyncSessionLocal
from app.middleware.coordinate_validation import coordinate_validation_middleware
from app.models.user import User

app = FastAPI(title=settings.app_name, version="0.1.0")

# CORS MUST BE FIRST - before any other middleware or routers
cors_origins = [origin.strip().rstrip("/") for origin in settings.cors_origins.split(",") if origin.strip()]
default_dev_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]
for default_origin in default_dev_origins:
    if default_origin not in cors_origins:
        cors_origins.append(default_origin)

# For development, be more permissive
if settings.app_env == "development":
    cors_origins.append("*")
    cors_origins.append("null")  # Allow file:// origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.app_env == "development" else cors_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Explicit OPTIONS preflight handler to catch any requests middleware misses
@app.options("/{rest_of_path:path}")
async def preflight_handler(request: Request, rest_of_path: str) -> JSONResponse:
    return JSONResponse(
        content={},
        headers={
            "Access-Control-Allow-Origin": request.headers.get("origin", "*"),
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS, PATCH",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Credentials": "true",
        },
    )

app.middleware("http")(coordinate_validation_middleware)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(api_router, prefix=settings.api_v1_prefix)
app.include_router(coverage.router, prefix=f"{settings.api_v1_prefix}/coverage", tags=["coverage"])
app.include_router(
    scenario_intelligence.router,
    prefix=f"{settings.api_v1_prefix}/scenarios",
    tags=["scenarios"],
)
app.include_router(
    digital_twin.router,
    prefix=f"{settings.api_v1_prefix}/digital-twin",
    tags=["digital-twin"],
)


@app.get("/healthz", tags=["health"])
async def healthz() -> dict:
    return {"status": "ok"}


@app.on_event("startup")
async def seed_default_test_user() -> None:
    email = "test@test.com"
    password = "test1234"
    async with AsyncSessionLocal() as session:
        existing = await session.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none() is not None:
            return
        session.add(User(email=email, hashed_password=get_password_hash(password)))
        await session.commit()
