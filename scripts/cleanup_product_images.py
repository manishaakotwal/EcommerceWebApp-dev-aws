import time

from app.db.session import SessionLocal
from app.repositories.product_repository import ProductRepository
from app.services.product_service import ProductService


with SessionLocal() as db:
    repository = ProductRepository(db)
    expired_uploads = repository.expired_image_uploads(int(time.time()))
    for upload in expired_uploads:
        repository.schedule_image_cleanup(upload.object_key)
        db.delete(upload)
    db.commit()

    deleted_objects = ProductService(db).drain_image_cleanup_queue()
    print(
        f"Expired upload records removed: {len(expired_uploads)}; "
        f"S3 objects deleted: {deleted_objects}"
    )
