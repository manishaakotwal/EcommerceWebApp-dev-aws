from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_customer
from app.db.dependencies import get_db
from app.models.customer import Customer
from app.schemas.order import EmptyOrderRequest, OrderListResponse, OrderResponse
from app.services.order_service import OrderConflict, OrderService


router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("/", response_model=OrderResponse, status_code=201)
def place_order(
    payload: EmptyOrderRequest,
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> OrderResponse:
    del payload
    try:
        return OrderService(db).place_order(customer.id)
    except OrderConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/", response_model=OrderListResponse)
def list_orders(
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> OrderListResponse:
    return OrderService(db).list_orders(customer.id)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> OrderResponse:
    order = OrderService(db).get_order(order_id, customer.id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
