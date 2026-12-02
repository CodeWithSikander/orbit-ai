"""FastAPI application entrypoint for ORBIT AI."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.assistant import router as assistant_router
from app.api.v1.router import api_router
from app.core.config import CORS_ORIGINS
from app.core.exceptions import AppError, UnauthorizedError

# Import all models on startup so SQLAlchemy mappers are fully configured.
import app.models  # noqa: F401

app = FastAPI(
    title="ORBIT AI",
    description="AI-powered Business Operations System",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CORS_ORIGINS),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Content-Disposition"],
)


@app.exception_handler(AppError)
def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
    """Translate domain and service exceptions into structured JSON error responses."""
    headers = {"WWW-Authenticate": "Bearer"} if isinstance(exc, UnauthorizedError) else None
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=headers,
    )


app.include_router(api_router)
app.include_router(assistant_router)


@app.get("/")
def root() -> dict[str, str]:
    """Return service banner and running status."""
    return {
        "message": "Welcome to ORBIT AI",
        "status": "Backend is running",
    }


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return application liveness status."""
    return {"status": "healthy"}
