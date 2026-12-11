"""FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from backend.api.projects import router as projects_router
from backend.api.generation import router as generation_router
from backend.config import get_settings
from backend.database.db import initialize_database
from backend.logging_config import configure_logging

configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        initialize_database()
        logger.info("Database initialized")
    except Exception:
        logger.exception("Database initialization failed")
        raise
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.include_router(projects_router)
app.include_router(generation_router)


@app.get("/health", tags=["health"])
def health_check():
    return {"status": "ok", "service": "ai-music-video-studio-api"}


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc: Exception):
    logger.exception("Unhandled API error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "An unexpected server error occurred."})
