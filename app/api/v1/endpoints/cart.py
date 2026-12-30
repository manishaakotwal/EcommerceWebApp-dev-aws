from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_customer
from app.db.dependencies import get_db
from app.models.customer import Customer
from app.schemas.cart import CartItemCreate, CartItemUpdate, CartMutationResponse, CartResponse
from app.services.cart_service import (
    CartNotFound,
    CartProductNotFound,
    CartService,
    CartValidationError,
)


router = APIRouter(prefix="/cart", tags=["Cart"])


def _raise_cart_error(error: Exception) -> None:
    if isinstance(error, CartNotFound):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, CartProductNotFound):
        raise HTTPException(status_code=404, detail=str(error)) from error
    if isinstance(error, CartValidationError):
        raise HTTPException(status_code=422, detail=str(error)) from error
    raise error


@router.get("/", response_model=CartResponse)
def read_cart(
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CartResponse:
    return CartService(db).read_cart(customer.id)


@router.post("/items", response_model=CartMutationResponse, status_code=201)
def add_cart_item(
    payload: CartItemCreate,
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CartMutationResponse:
    try:
        return CartService(db).add_item(customer.id, payload.product_id, payload.quantity)
    except (CartProductNotFound, CartValidationError) as exc:
        _raise_cart_error(exc)


@router.patch("/items/{item_id}", response_model=CartMutationResponse)
def update_cart_item(
    item_id: int,
    payload: CartItemUpdate,
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> CartMutationResponse:
    try:
        return CartService(db).update_item(customer.id, item_id, payload.quantity)
    except (CartNotFound, CartProductNotFound, CartValidationError) as exc:
        _raise_cart_error(exc)


@router.delete("/items/{item_id}", status_code=204, response_model=None)
def remove_cart_item(
    item_id: int,
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
) -> Response:
    try:
        CartService(db).remove_item(customer.id, item_id)
    except CartNotFound as exc:
        _raise_cart_error(exc)
    return Response(status_code=204)
