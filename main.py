from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
import logging
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware as OAuthMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from fastapi_swagger_ui_theme import setup_swagger_ui_theme
from contextlib import asynccontextmanager

from app.config import config
from app.database import get_db, engine
from app.auth.router import router as auth_router
from app.resolver.router import router as resolver_router
from app.folder.router import router as folder_router
from app.qr_code.router import router as qr_code_router
from app.analytics.router import router as analytics_router
from app.logger import setup_logging
from app.exceptions import (
    fhttp_exception_handler,
    validation_exception_handler,
    shttp_exception_handler,
    internal_server_error_handler,
)

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting up")
    try:
        yield
    finally:
        logger.info("Shutting down, disposing database engine")
        await engine.dispose()


app = FastAPI(
    docs_url=None,
    redoc_url=None,
    openapi_url="/openapi.json" if config.DEBUG else None,
    lifespan=lifespan,
)
if config.DEBUG:
    setup_swagger_ui_theme(
        app,
        title="InoQr Backend API Documentation",
        docs_path="/docs/",
        oauth2_redirect_url="/docs/",
        swagger_ui_parameters={
            "defaultModelsExpandDepth": 1,
            "syntaxHighlight": {"theme": "obsidian"},
            "persistAuthorization": True,
            "withCredentials": True,
            "filter": True,
            "displayRequestDuration": True,
        },
    )


app.add_middleware(
    OAuthMiddleware, secret_key=config.SECRET_KEY, https_only=not config.DEBUG
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_URL.rstrip("/")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.add_exception_handler(
    HTTPException,
    fhttp_exception_handler,
)
app.add_exception_handler(
    StarletteHTTPException,
    shttp_exception_handler,
)
app.add_exception_handler(
    Exception,
    internal_server_error_handler,
)
app.add_exception_handler(
    RequestValidationError,
    validation_exception_handler,
)


app.include_router(auth_router)
app.include_router(resolver_router)
app.include_router(qr_code_router)
app.include_router(folder_router)
app.include_router(analytics_router)


@app.get("/health/", tags=["Health"])
async def health_check(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ok"}
    except Exception:
        logger.exception("Health check failed")
        return JSONResponse(status_code=503, content={"status": "unhealthy"})


if __name__ == "__main__":
    import uvicorn as uv

    logger.info("Application has Started")

    uv.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
