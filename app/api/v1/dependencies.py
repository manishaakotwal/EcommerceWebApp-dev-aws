import time

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_session_token
from app.core.config import settings
from app.db.dependencies import get_db
from app.models.customer import Customer, CustomerSession


def get_current_customer(
    request: Request,
    db: Session = Depends(get_db),
) -> Customer:
    token = request.cookies.get("session_token")
    if not token:
        raise HTTPException(status_code=401, detail="Sign in required")

    session = db.scalar(
        select(CustomerSession).where(
            CustomerSession.token_hash == hash_session_token(token),
            CustomerSession.expires_at > int(time.time()),
        )
    )
    customer = db.get(Customer, session.customer_id) if session else None
    if customer is None:
        raise HTTPException(status_code=401, detail="Sign in required")
    return customer


def get_current_admin(customer: Customer = Depends(get_current_customer)) -> Customer:
    if customer.role != "admin" or customer.email.lower() not in settings.admin_email_set:
        raise HTTPException(status_code=403, detail="Admin access required")
    return customer