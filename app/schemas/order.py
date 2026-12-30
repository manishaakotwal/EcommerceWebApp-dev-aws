from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.cart import MutationStatus


class OrderItemResponse(BaseModel):
    product_id: int
    name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class OrderResponse(BaseModel):
    id: int
    items: list[OrderItemResponse]
    total: Decimal
    status: str
    created_at: datetime


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int


class EmptyOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")