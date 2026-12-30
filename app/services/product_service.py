import logging
import time
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.products import Product, ProductImageUpload
from app.repositories.product_repository import ProductRepository
from app.schemas.product import ProductListResponse, ProductResponse
from app.services import s3_service


logger = logging.getLogger(__name__)


def as_product_response(product: Product) -> ProductResponse:
    response = ProductResponse.model_validate(product)
    image_url = f"/api/v1/products/{product.id}/image" if product.image_key else None
    return response.model_copy(update={"image_url": image_url})


class ProductService:
    def __init__(self, db: Session):
        self.db = db
        self.products = ProductRepository(db)

    def list_products(
        self, category: str | None, query: str | None, skip: int, limit: int
    ) -> ProductListResponse:
        products, total = self.products.list_products(category, query, skip, limit)
        return ProductListResponse(
            items=[as_product_response(product) for product in products], total=total
        )

    def get_product(self, product_id: int) -> Product | None:
        return self.products.get(product_id)

    def create_product(self, values: dict) -> Product:
        product = self.products.add(Product(**values))
        self.db.commit()
        self.db.refresh(product)
        return product

    def update_product(self, product: Product, values: dict) -> Product:
        for field, value in values.items():
            setattr(product, field, value)
        self.db.commit()
        self.db.refresh(product)
        return product

    def begin_image_upload(
        self, product: Product, content_type: str, size: int
    ) -> dict[str, object]:
        if size > settings.s3_max_image_size_bytes:
            raise ValueError("Image exceeds the configured maximum size")
        upload_details = s3_service.create_product_image_upload_url(
            product.id, content_type, size
        )
        upload_id = str(uuid4())
        upload = ProductImageUpload(
            id=upload_id,
            product_id=product.id,
            object_key=str(upload_details["object_key"]),
            content_type=content_type,
            expected_size=size,
            expires_at=int(time.time()) + settings.s3_upload_url_ttl_seconds,
        )
        self.db.add(upload)
        self.db.commit()
        return {"upload_id": upload_id, **upload_details}

    def confirm_image_upload(
        self, product: Product, upload_id: str, object_key: str | None = None
    ) -> Product:
        upload = self.products.image_upload(upload_id, for_update=True)
        if upload is None or upload.product_id != product.id:
            raise LookupError("Image upload was not found for this product")
        if object_key is not None and object_key != upload.object_key:
            raise LookupError("Image key does not match the upload intent")
        if upload.expires_at <= int(time.time()):
            self.db.delete(upload)
            self.products.schedule_image_cleanup(upload.object_key)
            self.db.commit()
            self.drain_image_cleanup_queue()
            raise TimeoutError("Image upload has expired")

        s3_service.verify_uploaded_product_image(
            upload.object_key, upload.content_type, upload.expected_size
        )
        new_key = s3_service.promote_product_image(
            upload.object_key, product.id, upload.content_type
        )
        old_key = product.image_key
        product.image_key = new_key
        self.db.delete(upload)
        self.products.schedule_image_cleanup(upload.object_key)
        if old_key:
            self.products.schedule_image_cleanup(old_key)
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            try:
                s3_service.delete_product_image(new_key)
            except Exception:
                logger.exception("Could not clean up uncommitted product image %s", new_key)
            raise

        self.drain_image_cleanup_queue()
        self.db.refresh(product)
        return product

    def delete_image(self, product: Product) -> None:
        old_key = product.image_key
        product.image_key = None
        if old_key:
            self.products.schedule_image_cleanup(old_key)
        self.db.commit()
        self.drain_image_cleanup_queue()

    def delete_product(self, product: Product) -> None:
        uploads = self.products.image_uploads_for_product(product.id)
        pending_keys = [upload.object_key for upload in uploads]
        image_key = product.image_key
        for upload in uploads:
            self.db.delete(upload)
        for object_key in [*pending_keys, image_key]:
            if object_key:
                self.products.schedule_image_cleanup(object_key)
        self.db.delete(product)
        self.db.commit()
        self.drain_image_cleanup_queue()

    def drain_image_cleanup_queue(self, limit: int = 100) -> int:
        removed = 0
        for cleanup in self.products.pending_image_cleanups(limit):
            try:
                s3_service.delete_product_image(cleanup.object_key)
            except Exception:
                logger.exception("Could not remove product image object %s", cleanup.object_key)
                continue
            self.db.delete(cleanup)
            self.db.commit()
            removed += 1
        return removed
