from fastapi import FastAPI, HTTPException
import logging

from starlette.middleware.sessions import SessionMiddleware as OAuthMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from fastapi_swagger_ui_theme import setup_swagger_ui_theme

from app.config import config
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


app = FastAPI(
    docs_url=None,
    redoc_url=None,
    openapi_url="/openapi.json" if config.DEBUG else None,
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
            "filter": True,
            "displayRequestDuration": True,
        },
    )


app.add_middleware(
    OAuthMiddleware,
    secret_key=config.SECRET_KEY,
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


if __name__ == "__main__":
    import uvicorn as uv

    logging.getLogger(__name__).info("Application has Started")

    uv.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        reload_excludes=["**/logs/*"],
    )
