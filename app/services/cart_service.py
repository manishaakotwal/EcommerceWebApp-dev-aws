from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.customer import CartItem
from app.models.products import Product
from app.repositories.cart_repository import CartRepository
from app.schemas.cart import (
    CartItemResponse,
    CartMutationResponse,
    CartResponse,
)


class CartNotFound(Exception):
    pass


class CartProductNotFound(Exception):
    pass


class CartValidationError(Exception):
    pass


class CartService:
    def __init__(self, db: Session):
        self.db = db
        self.cart = CartRepository(db)

    @staticmethod
    def _item_response(item: CartItem, product: Product) -> CartItemResponse:
        return CartItemResponse(
            id=item.id,
            product_id=product.id,
            name=product.name,
            category=product.category,
            price=product.price,
            stock=product.stock,
            quantity=item.quantity,
            line_total=product.price * item.quantity,
        )

    @staticmethod
    def _total(rows: list[tuple[CartItem, Product]]) -> Decimal:
        return sum(
            (product.price * item.quantity for item, product in rows),
            start=Decimal("0.00"),
        )

    def read_cart(self, customer_id: int) -> CartResponse:
        rows = self.cart.rows_for_customer(customer_id)
        return CartResponse(
            items=[self._item_response(item, product) for item, product in rows],
            total=self._total(rows),
        )

    def add_item(
        self, customer_id: int, product_id: int, quantity: int
    ) -> CartMutationResponse:
        product = self.cart.product(product_id)
        if product is None:
            raise CartProductNotFound("Product not found")
        item = self.cart.item_for_product(customer_id, product_id)
        new_quantity = quantity + (item.quantity if item else 0)
        if new_quantity > product.stock:
            raise CartValidationError("Requested quantity exceeds stock")
        if item is None:
            item = CartItem(
                customer_id=customer_id,
                product_id=product.id,
                quantity=new_quantity,
            )
            self.cart.add(item)
        else:
            item.quantity = new_quantity
        self.db.commit()
        self.db.refresh(item)
        rows = self.cart.rows_for_customer(customer_id)
        return CartMutationResponse(
            item=self._item_response(item, product), total=self._total(rows)
        )

    def update_item(
        self, customer_id: int, item_id: int, quantity: int
    ) -> CartMutationResponse:
        item = self.cart.item(customer_id, item_id)
        if item is None:
            raise CartNotFound("Cart item not found")
        product = self.cart.product(item.product_id)
        if product is None:
            raise CartProductNotFound("Product not found")
        if quantity > product.stock:
            raise CartValidationError("Requested quantity exceeds stock")
        item.quantity = quantity
        self.db.commit()
        self.db.refresh(item)
        rows = self.cart.rows_for_customer(customer_id)
        return CartMutationResponse(
            item=self._item_response(item, product), total=self._total(rows)
        )

    def remove_item(self, customer_id: int, item_id: int) -> None:
        item = self.cart.item(customer_id, item_id)
        if item is None:
            raise CartNotFound("Cart item not found")
        self.cart.delete(item)
        self.db.commit()
