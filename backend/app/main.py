from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes import ai_assistant, auth, cart, collections, deals, link_preview, lists, media, moderation, products, search, social
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine, get_db
from app.services.scheduler import start_scheduler, stop_scheduler
from app.services.seed import ensure_default_categories

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        if settings.normalized_database_url.startswith("sqlite"):
            Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            ensure_default_categories(db)
    except SQLAlchemyError as exc:
        logger.error("Database startup initialization failed: %s", exc)
    if settings.environment != "test":
        start_scheduler()
    yield
    if settings.environment != "test":
        stop_scheduler()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Community-powered social shopping application — Discover products. Share good finds. Shop together.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.app_name, "environment": settings.environment}


@app.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except SQLAlchemyError as exc:
        logger.error("Readiness DB check failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection unavailable.",
        ) from exc


api_prefix = "/api/v1"
app.include_router(auth.router, prefix=api_prefix)
app.include_router(products.router, prefix=api_prefix)
app.include_router(social.router, prefix=api_prefix)
app.include_router(collections.router, prefix=api_prefix)
app.include_router(cart.router, prefix=api_prefix)
app.include_router(lists.router, prefix=api_prefix)
app.include_router(moderation.router, prefix=api_prefix)
app.include_router(media.router, prefix=api_prefix)
app.include_router(link_preview.router, prefix=api_prefix)
app.include_router(deals.router, prefix=api_prefix)
app.include_router(ai_assistant.router, prefix=api_prefix)
app.include_router(search.router, prefix=api_prefix)
