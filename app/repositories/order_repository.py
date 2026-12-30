from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.customer import CartItem
from app.models.order import Order, OrderItem
from app.models.products import Product


class OrderRepository:
    def __init__(self, db: Session):
        self.db = db

    def lock_cart_items(self, customer_id: int) -> list[CartItem]:
        return list(
            self.db.scalars(
                select(CartItem)
                .where(CartItem.customer_id == customer_id)
                .order_by(CartItem.product_id, CartItem.id)
                .with_for_update()
            ).all()
        )

    def lock_products(self, product_ids: list[int]) -> dict[int, Product]:
        if not product_ids:
            return {}
        products = self.db.scalars(
            select(Product)
            .where(Product.id.in_(product_ids))
            .order_by(Product.id)
            .with_for_update()
        ).all()
        return {product.id: product for product in products}

    def decrement_stock(self, product_id: int, quantity: int) -> bool:
        result = self.db.execute(
            update(Product)
            .where(Product.id == product_id, Product.stock >= quantity)
            .values(stock=Product.stock - quantity)
        )
        return result.rowcount == 1

    def add_order(self, order: Order) -> None:
        self.db.add(order)

    def add_order_item(self, item: OrderItem) -> None:
        self.db.add(item)

    def delete_cart_item(self, item: CartItem) -> None:
        self.db.delete(item)

    def items_for_order(self, order_id: int) -> list[OrderItem]:
        return list(
            self.db.scalars(
                select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id)
            ).all()
        )

    def orders_for_customer(self, customer_id: int) -> list[Order]:
        return list(
            self.db.scalars(
                select(Order)
                .where(Order.customer_id == customer_id)
                .order_by(Order.created_at.desc(), Order.id.desc())
            ).all()
        )

    def get_order_for_customer(self, order_id: int, customer_id: int) -> Order | None:
        return self.db.scalar(
            select(Order).where(
                Order.id == order_id,
                Order.customer_id == customer_id,
            )
        )
