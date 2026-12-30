from functools import lru_cache
import warnings
from io import BytesIO
from uuid import uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from PIL import Image, UnidentifiedImageError

from app.core.config import settings


IMAGE_TYPES = {
    "image/jpeg": ("jpg", "JPEG"),
    "image/png": ("png", "PNG"),
    "image/webp": ("webp", "WEBP"),
    "image/avif": ("avif", "AVIF"),
}
PRODUCT_IMAGE_PREFIX = "products/"
PENDING_IMAGE_PREFIX = "product-uploads/"


def _bucket_name() -> str:
    if not settings.s3_bucket_name:
        raise RuntimeError("S3_BUCKET_NAME is not configured")
    return settings.s3_bucket_name


@lru_cache(maxsize=1)
def _s3_client():
    return boto3.client(
        "s3",
        region_name=settings.aws_region,
        config=Config(
            retries={"mode": "standard", "max_attempts": 3},
            connect_timeout=3,
            read_timeout=10,
        ),
    )


def _validate_image_key(object_key: str) -> None:
    if ".." in object_key or not object_key.startswith(
        (PRODUCT_IMAGE_PREFIX, PENDING_IMAGE_PREFIX)
    ):
        raise ValueError("Invalid product image key")


def create_product_image_upload_url(
    product_id: int,
    content_type: str,
    size: int,
) -> dict[str, object]:
    """Create a short-lived, size- and content-type-bound S3 PUT URL."""
    image_type = IMAGE_TYPES.get(content_type)
    if image_type is None:
        raise ValueError("Only JPEG, PNG, WebP, and AVIF images are supported")
    if size < 1 or size > settings.s3_max_image_size_bytes:
        raise ValueError("Image size must be within the configured upload limit")

    extension, _ = image_type
    object_key = f"{PENDING_IMAGE_PREFIX}{product_id}/{uuid4().hex}.{extension}"
    try:
        upload_url = _s3_client().generate_presigned_url(
            "put_object",
            Params={
                "Bucket": _bucket_name(),
                "Key": object_key,
                "ContentType": content_type,
                "ContentLength": size,
            },
            ExpiresIn=settings.s3_upload_url_ttl_seconds,
            HttpMethod="PUT",
        )
    except BotoCoreError as exc:
        raise RuntimeError("Could not create an S3 upload policy") from exc
    return {
        "upload_url": upload_url,
        "object_key": object_key,
        "content_type": content_type,
        "expires_in": settings.s3_upload_url_ttl_seconds,
    }


def verify_uploaded_product_image(
    object_key: str,
    expected_content_type: str,
    expected_size: int,
) -> None:
    """Check S3 metadata, byte size, and decoded image format before confirming."""
    _validate_image_key(object_key)
    expected_image_type = IMAGE_TYPES.get(expected_content_type)
    if expected_image_type is None:
        raise ValueError("Unsupported image type")

    client = _s3_client()
    try:
        metadata = client.head_object(Bucket=_bucket_name(), Key=object_key)
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code")
        if error_code in {"404", "NoSuchKey", "NotFound"}:
            raise ValueError("Uploaded image was not found in S3") from exc
        raise RuntimeError("Could not inspect the uploaded image in S3") from exc
    except BotoCoreError as exc:
        raise RuntimeError("Could not inspect the uploaded image in S3") from exc
    actual_size = metadata.get("ContentLength")
    if actual_size != expected_size or actual_size > settings.s3_max_image_size_bytes:
        raise ValueError("Uploaded image size does not match the requested size")
    if metadata.get("ContentType") != expected_content_type:
        raise ValueError("Uploaded image content type does not match")

    try:
        response = client.get_object(Bucket=_bucket_name(), Key=object_key)
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code")
        if error_code in {"404", "NoSuchKey", "NotFound"}:
            raise ValueError("Uploaded image was not found in S3") from exc
        raise RuntimeError("Could not read the uploaded image from S3") from exc
    except BotoCoreError as exc:
        raise RuntimeError("Could not read the uploaded image from S3") from exc
    body = response["Body"]
    try:
        image_bytes = body.read(settings.s3_max_image_size_bytes + 1)
    finally:
        body.close()

    if len(image_bytes) != expected_size:
        raise ValueError("Uploaded image content size does not match")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(image_bytes)) as image:
                image_format = image.format
                width, height = image.size
                if width * height > settings.s3_max_image_pixels:
                    raise ValueError("Image dimensions exceed the configured limit")
                image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("Uploaded file is not a valid supported image") from exc

    if image_format != expected_image_type[1]:
        raise ValueError("Image contents do not match the declared content type")


def promote_product_image(object_key: str, product_id: int, content_type: str) -> str:
    """Move a verified pending image into the product's permanent S3 prefix."""
    _validate_image_key(object_key)
    image_type = IMAGE_TYPES.get(content_type)
    if image_type is None or not object_key.startswith(PENDING_IMAGE_PREFIX):
        raise ValueError("Invalid pending product image")

    extension, _ = image_type
    final_key = f"{PRODUCT_IMAGE_PREFIX}{product_id}/{uuid4().hex}.{extension}"
    client = _s3_client()
    try:
        client.copy_object(
            Bucket=_bucket_name(),
            Key=final_key,
            CopySource={"Bucket": _bucket_name(), "Key": object_key},
            ContentType=content_type,
            MetadataDirective="REPLACE",
        )
    except BotoCoreError as exc:
        raise RuntimeError("Could not promote the product image in S3") from exc
    return final_key


def create_product_image_download_url(object_key: str) -> str:
    """Create a short-lived URL for reading a private product image."""
    _validate_image_key(object_key)
    if not object_key.startswith(PRODUCT_IMAGE_PREFIX):
        raise ValueError("Only confirmed product images can be downloaded")
    try:
        return _s3_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": _bucket_name(), "Key": object_key},
            ExpiresIn=settings.s3_download_url_ttl_seconds,
            HttpMethod="GET",
        )
    except BotoCoreError as exc:
        raise RuntimeError("Could not create an S3 download URL") from exc


def delete_product_image(object_key: str) -> None:
    """Delete an image only when its key is inside an application-owned prefix."""
    _validate_image_key(object_key)
    _s3_client().delete_object(Bucket=_bucket_name(), Key=object_key)
