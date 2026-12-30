from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.order import Order, OrderItem
from app.repositories.order_repository import OrderRepository
from app.schemas.order import (
    OrderItemResponse,
    OrderListResponse,
    OrderResponse,
)


class OrderConflict(Exception):
    pass


class OrderService:
    def __init__(self, db: Session):
        self.db = db
        self.orders = OrderRepository(db)

    def _response(self, order: Order) -> OrderResponse:
        items = self.orders.items_for_order(order.id)
        return OrderResponse(
            id=order.id,
            items=[
                OrderItemResponse(
                    product_id=item.product_id,
                    name=item.product_name,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    line_total=item.unit_price * item.quantity,
                )
                for item in items
            ],
            total=order.total,
            status=order.status,
            created_at=order.created_at,
        )

    def place_order(self, customer_id: int) -> OrderResponse:
        try:
            cart_items = self.orders.lock_cart_items(customer_id)
            if not cart_items:
                raise OrderConflict("Cart is empty")

            products = self.orders.lock_products(
                sorted({item.product_id for item in cart_items})
            )
            if any(
                item.product_id not in products
                or item.quantity > products[item.product_id].stock
                for item in cart_items
            ):
                raise OrderConflict("Cart contains unavailable quantities")

            total = sum(
                (
                    products[item.product_id].price * item.quantity
                    for item in cart_items
                ),
                start=Decimal("0.00"),
            )
            order = Order(customer_id=customer_id, status="preparing", total=total)
            self.orders.add_order(order)
            self.db.flush()

            for cart_item in cart_items:
                product = products[cart_item.product_id]
                if not self.orders.decrement_stock(product.id, cart_item.quantity):
                    raise OrderConflict("Requested quantity is no longer available")
                self.orders.add_order_item(
                    OrderItem(
                        order_id=order.id,
                        product_id=product.id,
                        product_name=product.name,
                        quantity=cart_item.quantity,
                        unit_price=product.price,
                    )
                )
                self.orders.delete_cart_item(cart_item)

            self.db.commit()
            self.db.refresh(order)
            return self._response(order)
        except Exception:
            self.db.rollback()
            raise

    def list_orders(self, customer_id: int) -> OrderListResponse:
        orders = self.orders.orders_for_customer(customer_id)
        return OrderListResponse(
            items=[self._response(order) for order in orders],
            total=len(orders),
        )

    def get_order(self, order_id: int, customer_id: int) -> OrderResponse | None:
        order = self.orders.get_order_for_customer(order_id, customer_id)
        return self._response(order) if order is not None else None
