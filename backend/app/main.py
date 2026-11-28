from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine
from app.routers import (
    addresses,
    admin_analytics,
    auth,
    bookings,
    disputes,
    matching,
    provider_ops,
    providers,
    recommendations,
    reviews,
    services,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Safe idempotent table creation for any newly added Module 3 tables
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="3.0.0",
    docs_url="/docs",
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (
    auth,
    addresses,
    services,
    providers,
    matching,
    bookings,
    provider_ops,
    reviews,
    disputes,
    admin_analytics,
    recommendations,
):
    app.include_router(module.router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "modules": [1, 2, 3]}
