from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.products import Product, ProductImageCleanup, ProductImageUpload


class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_products(self, category: str | None, query: str | None, skip: int, limit: int):
        statement = select(Product)
        count_statement = select(func.count()).select_from(Product)
        if category is not None:
            statement = statement.where(Product.category.ilike(category))
            count_statement = count_statement.where(Product.category.ilike(category))
        if query is not None:
            statement = statement.where(Product.name.ilike(f"%{query}%"))
            count_statement = count_statement.where(Product.name.ilike(f"%{query}%"))
        total = self.db.scalar(count_statement) or 0
        products = self.db.scalars(statement.offset(skip).limit(limit)).all()
        return products, total

    def get(self, product_id: int, *, for_update: bool = False) -> Product | None:
        statement = select(Product).where(Product.id == product_id)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def add(self, product: Product) -> Product:
        self.db.add(product)
        return product

    def image_upload(self, upload_id: str, *, for_update: bool = False) -> ProductImageUpload | None:
        statement = select(ProductImageUpload).where(ProductImageUpload.id == upload_id)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)

    def image_uploads_for_product(self, product_id: int) -> list[ProductImageUpload]:
        return list(
            self.db.scalars(
                select(ProductImageUpload).where(ProductImageUpload.product_id == product_id)
            ).all()
        )

    def schedule_image_cleanup(self, object_key: str) -> None:
        existing = self.db.scalar(
            select(ProductImageCleanup).where(ProductImageCleanup.object_key == object_key)
        )
        if existing is None:
            self.db.add(ProductImageCleanup(object_key=object_key))

    def image_cleanup(self, object_key: str) -> ProductImageCleanup | None:
        return self.db.scalar(
            select(ProductImageCleanup).where(ProductImageCleanup.object_key == object_key)
        )

    def expired_image_uploads(self, expires_before: int, limit: int = 100) -> list[ProductImageUpload]:
        return list(
            self.db.scalars(
                select(ProductImageUpload)
                .where(ProductImageUpload.expires_at <= expires_before)
                .order_by(ProductImageUpload.expires_at)
                .limit(limit)
                .with_for_update()
            ).all()
        )

    def pending_image_cleanups(self, limit: int = 100) -> list[ProductImageCleanup]:
        return list(
            self.db.scalars(
                select(ProductImageCleanup).order_by(ProductImageCleanup.id).limit(limit)
            ).all()
        )
