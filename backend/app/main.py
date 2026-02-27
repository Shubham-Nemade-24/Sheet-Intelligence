"""
FastAPI application entry point.
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings
from app.utils.database import create_tables

# Import models so tables are created
from app.auth.models import User  # noqa: F401
from app.sheets.models import SheetRegistry, SheetColumn  # noqa: F401
from app.documents.models import IngestionLog  # noqa: F401
from app.visualization.models import GeneratedReport  # noqa: F401
from app.core.models import ActivityLog, ValidationRule, ExtractionPreview  # noqa: F401

# Import routers
from app.auth.router import router as auth_router
from app.sheets.router import router as sheets_router
from app.documents.router import router as documents_router
from app.visualization.router import router as viz_router
from app.rag.router import router as rag_router
from app.core.router import router as core_router

settings = get_settings()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("Starting AI Sheet Intelligence...")
    create_tables()
    logger.info("Database tables created")

    from app.services.google_sheets import get_service_account_email
    email = get_service_account_email()
    if email:
        logger.info(f"Service account email: {email}")

    yield
    logger.info("Shutting down...")


app = FastAPI(
    title="AI Sheet Intelligence",
    description="Multi-user AI-powered document extraction & Google Sheets integration",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS — allow React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth_router)
app.include_router(sheets_router)
app.include_router(documents_router)
app.include_router(viz_router)
app.include_router(rag_router)
app.include_router(core_router)


@app.get("/api/config/service-account")
def get_service_account_info():
    """Get the service account email for sharing Google Sheets."""
    from app.services.google_sheets import get_service_account_email
    email = get_service_account_email()
    return {"email": email or "Not configured"}

