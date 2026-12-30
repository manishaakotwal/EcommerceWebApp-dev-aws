from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import CartItem
from app.models.products import Product


class CartRepository:
    def __init__(self, db: Session):
        self.db = db

    def rows_for_customer(self, customer_id: int) -> list[tuple[CartItem, Product]]:
        return list(
            self.db.execute(
                select(CartItem, Product)
                .join(Product, Product.id == CartItem.product_id)
                .where(CartItem.customer_id == customer_id)
                .order_by(CartItem.id)
            ).all()
        )

    def product(self, product_id: int) -> Product | None:
        return self.db.get(Product, product_id)

    def item_for_product(self, customer_id: int, product_id: int) -> CartItem | None:
        return self.db.scalar(
            select(CartItem).where(
                CartItem.customer_id == customer_id,
                CartItem.product_id == product_id,
            )
        )

    def item(self, customer_id: int, item_id: int) -> CartItem | None:
        return self.db.scalar(
            select(CartItem).where(
                CartItem.id == item_id,
                CartItem.customer_id == customer_id,
            )
        )

    def add(self, item: CartItem) -> None:
        self.db.add(item)

    def delete(self, item: CartItem) -> None:
        self.db.delete(item)
