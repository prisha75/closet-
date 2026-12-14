"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import settings
from app.database import Base, engine
from app.errors import register_error_handlers
from app.middleware import RequestIDMiddleware
from app.routers.account import router as account_router
from app.routers.auth import limiter
from app.routers.auth import router as auth_router
from app.routers.health import router as health_router
from app.routers.history import router as history_router
from app.routers.items import router as items_router
from app.routers.outfits import router as outfits_router
from app.routers.preferences import router as preferences_router
from app.services.rules_loader import load_rules


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create private folders and validate startup dependencies."""
    settings.validate_startup()
    settings.base_directory.joinpath("data").mkdir(parents=True, exist_ok=True)
    _ = settings.storage_path
    app.state.rules = load_rules(settings.rules_file)
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="ClosetMuse API", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestIDMiddleware)
register_error_handlers(app)

app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(account_router, prefix="/api/v1")
app.include_router(items_router, prefix="/api/v1")
app.include_router(preferences_router, prefix="/api/v1")
app.include_router(outfits_router, prefix="/api/v1")
app.include_router(history_router, prefix="/api/v1")
