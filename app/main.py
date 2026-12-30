
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.dependencies import get_db
from app.api.v1.router import api_router

app = FastAPI(
    title="E-commerce Backend",
    description="A learning project for a production-style e-commerce API",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_origin,
        *(
            ["http://localhost:5173", "http://127.0.0.1:5173"]
            if settings.app_env == "development"
            else []
        ),
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)
if settings.google_auth_enabled:
    from starlette.middleware.sessions import SessionMiddleware

    app.add_middleware(SessionMiddleware, secret_key=settings.oauth_state_secret, max_age=settings.session_max_age_seconds, same_site="lax", https_only=settings.session_cookie_secure)

app.include_router(api_router, prefix="/api/v1")


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail={"status": "unavailable", "services": {"database": "unavailable"}},
        ) from exc
    return {"status": "healthy", "services": {"database": "healthy"}}


@app.get("/")
def root():
    return {"message": "E-commerce API is running"}


