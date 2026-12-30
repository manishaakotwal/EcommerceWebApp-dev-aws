from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_admin
from app.db.dependencies import get_db
from app.models.products import Product
from app.schemas.product import (
    ProductCreate,
    ProductImageConfirmRequest,
    ProductImageUploadRequest,
    ProductImageUploadResponse,
    ProductListResponse,
    ProductPatch,
    ProductReplace,
    ProductResponse,
)
from app.services import s3_service
from app.services.product_service import ProductService, as_product_response


router = APIRouter(prefix="/products", tags=["Products"])


def _get_product_or_404(service: ProductService, product_id: int) -> Product:
    product = service.get_product(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.get("/", response_model=ProductListResponse)
def list_products(
    db: Session = Depends(get_db),
    category: str | None = None,
    q: str | None = Query(default=None, min_length=1, max_length=100),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
):
    return ProductService(db).list_products(category, q, skip, limit)


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = _get_product_or_404(ProductService(db), product_id)
    return as_product_response(product)


@router.get("/{product_id}/image", include_in_schema=False)
def get_product_image(product_id: int, db: Session = Depends(get_db)):
    product = _get_product_or_404(ProductService(db), product_id)
    if not product.image_key:
        raise HTTPException(status_code=404, detail="Product image not found")
    try:
        download_url = s3_service.create_product_image_download_url(product.image_key)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Product image is unavailable") from exc
    return RedirectResponse(
        download_url,
        status_code=307,
        headers={"Cache-Control": "no-store"},
    )


@router.post("/", response_model=ProductResponse, status_code=201)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
):
    product = ProductService(db).create_product(payload.model_dump())
    return as_product_response(product)


@router.put("/{product_id}", response_model=ProductResponse)
def replace_product(
    product_id: int,
    payload: ProductReplace,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
):
    service = ProductService(db)
    product = _get_product_or_404(service, product_id)
    return as_product_response(service.update_product(product, payload.model_dump()))


@router.patch("/{product_id}", response_model=ProductResponse)
def patch_product(
    product_id: int,
    payload: ProductPatch,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
):
    changes = payload.model_dump(exclude_unset=True)
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Product fields cannot be null")
    service = ProductService(db)
    product = _get_product_or_404(service, product_id)
    return as_product_response(service.update_product(product, changes))


@router.delete("/{product_id}", status_code=204, response_model=None)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> Response:
    service = ProductService(db)
    product = _get_product_or_404(service, product_id)
    service.delete_product(product)
    return Response(status_code=204)


@router.post(
    "/{product_id}/image-upload",
    response_model=ProductImageUploadResponse,
    status_code=201,
)
def begin_product_image_upload(
    product_id: int,
    payload: ProductImageUploadRequest,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
):
    service = ProductService(db)
    product = _get_product_or_404(service, product_id)
    try:
        return service.begin_image_upload(product, payload.content_type, payload.size)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/{product_id}/image/confirm", response_model=ProductResponse)
def confirm_product_image_upload(
    product_id: int,
    payload: ProductImageConfirmRequest,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
):
    service = ProductService(db)
    product = _get_product_or_404(service, product_id)
    try:
        confirmed = service.confirm_image_upload(
            product, payload.upload_id, payload.object_key
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Image storage is unavailable") from exc
    return as_product_response(confirmed)


@router.delete("/{product_id}/image", status_code=204, response_model=None)
def delete_product_image(
    product_id: int,
    db: Session = Depends(get_db),
    _: object = Depends(get_current_admin),
) -> Response:
    service = ProductService(db)
    product = _get_product_or_404(service, product_id)
    service.delete_image(product)
    return Response(status_code=204)
