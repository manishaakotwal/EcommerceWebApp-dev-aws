from decimal import Decimal

from pydantic import BaseModel, Field


class CartItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=99)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0, le=99)


class CartItemResponse(BaseModel):
    id: int
    product_id: int
    name: str
    category: str
    price: Decimal
    stock: int
    quantity: int
    line_total: Decimal


class CartResponse(BaseModel):
    items: list[CartItemResponse]
    total: Decimal


class CartMutationResponse(BaseModel):
    item: CartItemResponse
    total: Decimal


class MutationStatus(BaseModel):
    status: str