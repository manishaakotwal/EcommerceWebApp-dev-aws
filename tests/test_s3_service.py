import json
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from unittest.mock import Mock

import boto3
import pytest
from PIL import Image

from app.core.config import settings
from app.services import s3_service


def make_image(format_name: str = "PNG") -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (8, 8), color="green").save(buffer, format=format_name)
    return buffer.getvalue()


def test_put_upload_url_signs_content_type_and_exact_size(monkeypatch):
    client = Mock()
    client.generate_presigned_url.return_value = "https://bucket.s3.amazonaws.com/signed-put"
    monkeypatch.setattr(settings, "s3_bucket_name", "test-bucket")
    monkeypatch.setattr(s3_service, "_s3_client", lambda: client)

    ticket = s3_service.create_product_image_upload_url(7, "image/png", 128)

    assert ticket["object_key"].startswith("product-uploads/7/")
    assert ticket["upload_url"] == "https://bucket.s3.amazonaws.com/signed-put"
    assert ticket["content_type"] == "image/png"
    call = client.generate_presigned_url.call_args
    assert call.args == ("put_object",)
    assert call.kwargs["Params"]["ContentType"] == "image/png"
    assert call.kwargs["Params"]["ContentLength"] == 128
    assert call.kwargs["HttpMethod"] == "PUT"

    with pytest.raises(ValueError, match="Only JPEG"):
        s3_service.create_product_image_upload_url(7, "text/html", 10)
    with pytest.raises(ValueError, match="size"):
        s3_service.create_product_image_upload_url(
            7, "image/png", settings.s3_max_image_size_bytes + 1
        )


def test_boto3_put_url_signature_includes_required_headers(monkeypatch):
    client = boto3.client(
        "s3",
        region_name="ap-south-1",
        aws_access_key_id="test-access-key",
        aws_secret_access_key="test-secret-key",
    )
    monkeypatch.setattr(settings, "s3_bucket_name", "test-bucket")
    monkeypatch.setattr(s3_service, "_s3_client", lambda: client)

    ticket = s3_service.create_product_image_upload_url(7, "image/avif", 512)
    signed_headers = parse_qs(urlparse(ticket["upload_url"]).query)[
        "X-Amz-SignedHeaders"
    ][0].split(";")

    assert ticket["content_type"] == "image/avif"
    assert {"content-length", "content-type", "host"}.issubset(signed_headers)


def test_verify_uploaded_image_checks_actual_bytes_and_metadata(monkeypatch):
    image_bytes = make_image()
    client = Mock()
    client.head_object.return_value = {
        "ContentLength": len(image_bytes),
        "ContentType": "image/png",
    }
    client.get_object.return_value = {"Body": BytesIO(image_bytes)}
    monkeypatch.setattr(settings, "s3_bucket_name", "test-bucket")
    monkeypatch.setattr(s3_service, "_s3_client", lambda: client)

    s3_service.verify_uploaded_product_image(
        "product-uploads/7/image.png", "image/png", len(image_bytes)
    )

    with pytest.raises(ValueError, match="does not match"):
        s3_service.verify_uploaded_product_image(
            "product-uploads/7/image.png", "image/png", len(image_bytes) + 1
        )


def test_verify_uploaded_image_rejects_spoofed_content_type(monkeypatch):
    image_bytes = make_image("JPEG")
    client = Mock()
    client.head_object.return_value = {
        "ContentLength": len(image_bytes),
        "ContentType": "image/png",
    }
    client.get_object.return_value = {"Body": BytesIO(image_bytes)}
    monkeypatch.setattr(settings, "s3_bucket_name", "test-bucket")
    monkeypatch.setattr(s3_service, "_s3_client", lambda: client)

    with pytest.raises(ValueError, match="contents do not match"):
        s3_service.verify_uploaded_product_image(
            "product-uploads/7/image.png", "image/png", len(image_bytes)
        )


def test_avif_content_is_supported_and_verified(monkeypatch):
    image_bytes = make_image("AVIF")
    client = Mock()
    client.head_object.return_value = {
        "ContentLength": len(image_bytes),
        "ContentType": "image/avif",
    }
    client.get_object.return_value = {"Body": BytesIO(image_bytes)}
    monkeypatch.setattr(settings, "s3_bucket_name", "test-bucket")
    monkeypatch.setattr(s3_service, "_s3_client", lambda: client)

    s3_service.verify_uploaded_product_image(
        "product-uploads/7/image.avif", "image/avif", len(image_bytes)
    )


def test_s3_image_keys_are_prefix_restricted():
    with pytest.raises(ValueError, match="Invalid product image key"):
        s3_service.delete_product_image("other-bucket/private.png")
    with pytest.raises(ValueError, match="Invalid product image key"):
        s3_service.delete_product_image("products/../private.png")


def test_bucket_cors_policy_allows_storefront_upload_and_image_reads():
    cors_path = Path(__file__).parents[1] / "infra" / "s3-cors.json"
    configuration = json.loads(cors_path.read_text(encoding="utf-8"))
    rules = configuration["CORSRules"]
    assert any(
        {"PUT", "GET"}.issubset(set(rule["AllowedMethods"]))
        and "*" in rule["AllowedHeaders"]
        and "http://localhost:5173" in rule["AllowedOrigins"]
        for rule in rules
    )
