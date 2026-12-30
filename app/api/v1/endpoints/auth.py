import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from starlette.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_customer
from app.core.config import settings
from app.core.security import (
    create_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.db.dependencies import get_db
from app.models.customer import Customer, CustomerSession
from app.schemas.customer import CustomerCredentials, CustomerRegistration, SessionResponse


router = APIRouter(prefix="/auth", tags=["Authentication"])


def _role_for_email(email: str) -> str:
    return "admin" if email in settings.admin_email_set else "customer"


def _set_session(response: Response, customer: Customer, db: Session) -> SessionResponse:
    token = create_session_token()
    db.add(CustomerSession(customer_id=customer.id, token_hash=hash_session_token(token), expires_at=int(time.time()) + settings.session_max_age_seconds))
    db.commit()
    response.set_cookie(key="session_token", value=token, max_age=settings.session_max_age_seconds, httponly=True, secure=settings.session_cookie_secure, samesite="lax", path="/api/v1")
    return SessionResponse(customer=customer)


@router.post("/register", response_model=SessionResponse, status_code=201)
def register_customer(payload: CustomerRegistration, response: Response, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.scalar(select(Customer).where(Customer.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with that email already exists")
    customer = Customer(name=payload.name.strip(), email=email, password_hash=hash_password(payload.password), role=_role_for_email(email))
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return _set_session(response, customer, db)


@router.post("/session", response_model=SessionResponse)
def create_customer_session(
    payload: CustomerCredentials,
    response: Response,
    db: Session = Depends(get_db),
):
    customer = db.scalar(
        select(Customer).where(Customer.email == payload.email.strip().lower())
    )
    if customer is None or not verify_password(payload.password, customer.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if customer.email in settings.admin_email_set and customer.role != "admin":
        customer.role = "admin"
        db.commit()
    return _set_session(response, customer, db)


@router.get("/me", response_model=SessionResponse)
def restore_customer_session(customer: Customer = Depends(get_current_customer)):
    return SessionResponse(customer=customer)


@router.get("/google/login")
async def google_login(request: Request):
    if not settings.google_auth_enabled:
        raise HTTPException(status_code=404, detail="Google authentication is disabled")
    from authlib.integrations.starlette_client import OAuth

    oauth = OAuth()
    oauth.register("google", client_id=settings.google_client_id, client_secret=settings.google_client_secret, server_metadata_url="https://accounts.google.com/.well-known/openid-configuration", client_kwargs={"scope": "openid email profile"})
    return await oauth.google.authorize_redirect(request, settings.google_redirect_uri)


@router.get("/google/callback")
async def google_callback(request: Request, db: Session = Depends(get_db)):
    if not settings.google_auth_enabled:
        raise HTTPException(status_code=404, detail="Google authentication is disabled")
    from authlib.integrations.starlette_client import OAuth

    oauth = OAuth()
    oauth.register("google", client_id=settings.google_client_id, client_secret=settings.google_client_secret, server_metadata_url="https://accounts.google.com/.well-known/openid-configuration", client_kwargs={"scope": "openid email profile"})
    token = await oauth.google.authorize_access_token(request)
    userinfo = token.get("userinfo") or await oauth.google.userinfo(token=token)
    email = str(userinfo.get("email", "")).strip().lower()
    if not email or not userinfo.get("email_verified", False):
        raise HTTPException(status_code=400, detail="Google account email is not verified")
    customer = db.scalar(select(Customer).where(Customer.email == email))
    if customer is None:
        customer = Customer(name=str(userinfo.get("name") or email.split("@", 1)[0]), email=email, password_hash=hash_password(create_session_token()), role=_role_for_email(email))
        db.add(customer)
        db.commit()
        db.refresh(customer)
    response = RedirectResponse(url=settings.frontend_origin, status_code=303)
    _set_session(response, customer, db)
    return response


@router.delete("/session", status_code=204, response_model=None)
def delete_customer_session(
    request: Request,
    response: Response,
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> None:
    token = request.cookies.get("session_token")
    session = db.scalar(
        select(CustomerSession).where(
            CustomerSession.customer_id == customer.id,
            CustomerSession.token_hash == hash_session_token(token or ""),
        )
    )
    if session is not None:
        db.delete(session)
        db.commit()
    response.delete_cookie(key="session_token", path="/api/v1")