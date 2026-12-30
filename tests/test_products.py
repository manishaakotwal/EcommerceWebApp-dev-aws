from unittest.mock import Mock

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.core.config import settings
from app.db.base import Base
from app.db.dependencies import get_db
from app.main import app
from app.models.customer import Customer
from app.models.order import Order
from app.models.products import Product, ProductImageCleanup
from app.services import s3_service
from app.services.product_service import ProductService


engine = create_engine(
    "sqlite+pysqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def setup_function():
    client.cookies.clear()
    settings.admin_emails = "root@gmail.com"
    Base.metadata.create_all(bind=engine)


def teardown_function():
    Base.metadata.drop_all(bind=engine)


def register(email="root@gmail.com", name="Admin User"):
    return client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "strong-password"},
    )


def test_product_crud():
    assert register().status_code == 201
    created = client.post(
        "/api/v1/products/",
        json={"name": "Desk Lamp", "category": "home", "price": 29.99, "stock": 8},
    )
    assert created.status_code == 201
    product = created.json()
    assert product["id"] > 0

    listed = client.get("/api/v1/products/?category=home")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert len(listed.json()["items"]) == 1

    fetched = client.get(f"/api/v1/products/{product['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Desk Lamp"

    patched = client.patch(
        f"/api/v1/products/{product['id']}",
        json={"stock": 3},
    )
    assert patched.status_code == 200
    assert patched.json()["stock"] == 3

    deleted = client.delete(f"/api/v1/products/{product['id']}")
    assert deleted.status_code == 204

    missing = client.get(f"/api/v1/products/{product['id']}")
    assert missing.status_code == 404


def test_product_validation():
    assert register().status_code == 201
    response = client.post(
        "/api/v1/products/",
        json={"name": "A", "category": "home", "price": 0, "stock": -1},
    )
    assert response.status_code == 422


def test_customer_registration_duplicate_and_session_restoration():
    registered = register("shopper@example.com", "Shopper")
    assert registered.status_code == 201
    assert registered.json()["customer"]["role"] == "customer"
    assert client.get("/api/v1/auth/me").json()["customer"]["email"] == "shopper@example.com"

    duplicate = register("SHOPPER@example.com", "Another Shopper")
    assert duplicate.status_code == 409


def test_customer_cannot_write_products_but_can_read_them():
    assert register("shopper@example.com", "Shopper").status_code == 201
    denied = client.post(
        "/api/v1/products/",
        json={"name": "Desk Lamp", "category": "home", "price": 29.99, "stock": 8},
    )
    assert denied.status_code == 403
    assert client.get("/api/v1/products/").status_code == 200


def test_admin_bootstrap_can_write_products():
    assert register().json()["customer"]["role"] == "admin"
    created = client.post(
        "/api/v1/products/",
        json={"name": "Desk Lamp", "category": "home", "price": 29.99, "stock": 8},
    )
    assert created.status_code == 201


def test_google_auth_is_disabled_without_complete_configuration():
    settings.google_client_id = None
    settings.google_client_secret = None
    settings.google_redirect_uri = None
    settings.oauth_state_secret = None
    assert client.get("/api/v1/auth/google/login").status_code == 404


def test_health_reports_database_readiness():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "services": {"database": "healthy"},
    }


def test_customer_cart_order_flow_does_not_collect_payment():
    with TestingSessionLocal() as db:
        product = Product(
            name="Cedar Travel Mug",
            category="Camp Kitchen",
            description="Recycled stainless steel, 355 ml.",
            price=24,
            stock=2,
        )
        customer = Customer(
            name="Avery Morgan",
            email="avery@example.com",
            password_hash=hash_password("trail-password"),
        )
        db.add_all([product, customer])
        db.commit()
        db.refresh(product)
        product_id = product.id

    store_client = TestClient(app)
    assert store_client.get("/api/v1/cart/").status_code == 401
    signed_in = store_client.post(
        "/api/v1/auth/session",
        json={"email": "avery@example.com", "password": "trail-password"},
    )
    assert signed_in.status_code == 200
    assert "session_token" in store_client.cookies

    added = store_client.post(
        "/api/v1/cart/items",
        json={"product_id": product.id, "quantity": 1},
    )
    assert added.status_code == 201
    assert added.json()["total"] == "24.00"
    over_stock = store_client.post(
        "/api/v1/cart/items",
        json={"product_id": product_id, "quantity": 2},
    )
    assert over_stock.status_code == 422
    payment_payload = store_client.post(
        "/api/v1/orders/",
        json={"payment_method": "card"},
    )
    assert payment_payload.status_code == 422

    placed = store_client.post("/api/v1/orders/", json={})
    assert placed.status_code == 201
    order = placed.json()
    assert order["total"] == "24.00"
    assert order["status"] == "preparing"
    assert "payment" not in order
    assert "payment_method" not in order

    with TestingSessionLocal() as db:
        remaining = db.get(Product, product_id)
        assert remaining.stock == 1
    assert store_client.get("/api/v1/cart/").json() == {"items": [], "total": "0.00"}
    assert store_client.get("/api/v1/orders/").json()["total"] == 1
    assert store_client.post("/api/v1/orders/", json={}).status_code == 409

    signed_out = store_client.delete("/api/v1/auth/session")
    assert signed_out.status_code == 204
    assert store_client.get("/api/v1/cart/").status_code == 401


def test_order_conflict_rolls_back_inventory_and_preserves_cart():
    assert register("shopper@example.com", "Shopper").status_code == 201
    with TestingSessionLocal() as db:
        product = Product(
            name="Trail Bottle",
            category="Camp Kitchen",
            price=18,
            stock=2,
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        product_id = product.id

    store_client = TestClient(app)
    assert store_client.post(
        "/api/v1/auth/session",
        json={"email": "shopper@example.com", "password": "strong-password"},
    ).status_code == 200
    assert store_client.post(
        "/api/v1/cart/items", json={"product_id": product_id, "quantity": 1}
    ).status_code == 201

    with TestingSessionLocal() as db:
        db.get(Product, product_id).stock = 0
        db.commit()

    response = store_client.post("/api/v1/orders/", json={})
    assert response.status_code == 409
    assert response.json()["detail"] == "Cart contains unavailable quantities"
    assert store_client.get("/api/v1/cart/").json()["items"][0]["quantity"] == 1
    with TestingSessionLocal() as db:
        assert db.get(Product, product_id).stock == 0
        assert db.query(Order).count() == 0


def test_product_image_upload_replacement_retrieval_and_removal(monkeypatch):
    assert register().status_code == 201
    created = client.post(
        "/api/v1/products/",
        json={"name": "Field Bottle", "category": "Camp Kitchen", "price": 18, "stock": 4},
    )
    assert created.status_code == 201
    product_id = created.json()["id"]

    pending_keys = iter(
        [
            f"product-uploads/{product_id}/first.png",
            f"product-uploads/{product_id}/second.png",
        ]
    )

    def create_upload(product_id, content_type, size):
        object_key = next(pending_keys)
        return {
            "upload_url": "https://s3.example/upload",
            "object_key": object_key,
            "content_type": content_type,
            "expires_in": 300,
        }

    monkeypatch.setattr(
        s3_service,
        "create_product_image_upload_url",
        create_upload,
    )
    final_keys = iter(
        [f"products/{product_id}/first.png", f"products/{product_id}/second.png"]
    )
    monkeypatch.setattr(s3_service, "verify_uploaded_product_image", lambda *args: None)
    monkeypatch.setattr(
        s3_service, "promote_product_image", lambda *args: next(final_keys)
    )
    deleted_keys = []
    monkeypatch.setattr(s3_service, "delete_product_image", deleted_keys.append)

    first_ticket = client.post(
        f"/api/v1/products/{product_id}/image-upload",
        json={"content_type": "image/png", "size": 128},
    )
    assert first_ticket.status_code == 201
    mismatched_key = client.post(
        f"/api/v1/products/{product_id}/image/confirm",
        json={"upload_id": first_ticket.json()["upload_id"], "object_key": "products/other/image.png"},
    )
    assert mismatched_key.status_code == 404
    first_confirm = client.post(
        f"/api/v1/products/{product_id}/image/confirm",
        json={"upload_id": first_ticket.json()["upload_id"], "object_key": first_ticket.json()["object_key"]},
    )
    assert first_confirm.status_code == 200
    assert first_confirm.json()["image_url"] == f"/api/v1/products/{product_id}/image"
    assert f"product-uploads/{product_id}/first.png" in deleted_keys

    second_ticket = client.post(
        f"/api/v1/products/{product_id}/image-upload",
        json={"content_type": "image/png", "size": 128},
    )
    second_confirm = client.post(
        f"/api/v1/products/{product_id}/image/confirm",
        json={"upload_id": second_ticket.json()["upload_id"], "object_key": second_ticket.json()["object_key"]},
    )
    assert second_confirm.status_code == 200
    assert f"products/{product_id}/first.png" in deleted_keys

    monkeypatch.setattr(
        s3_service,
        "create_product_image_download_url",
        lambda object_key: "https://s3.example/signed-image",
    )
    image_response = client.get(
        f"/api/v1/products/{product_id}/image", follow_redirects=False
    )
    assert image_response.status_code == 307
    assert image_response.headers["location"] == "https://s3.example/signed-image"
    assert image_response.headers["cache-control"] == "no-store"

    removed = client.delete(f"/api/v1/products/{product_id}/image")
    assert removed.status_code == 204
    assert f"products/{product_id}/second.png" in deleted_keys
    assert client.get(f"/api/v1/products/{product_id}").json()["image_url"] is None


def test_product_delete_keeps_failed_s3_cleanup_retryable(monkeypatch):
    assert register().status_code == 201
    with TestingSessionLocal() as db:
        product = Product(
            name="Camp Lantern",
            category="Camp Kitchen",
            price=32,
            stock=3,
            image_key="products/1/lantern.png",
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        product_id = product.id
        object_key = product.image_key

    monkeypatch.setattr(
        s3_service,
        "delete_product_image",
        Mock(side_effect=RuntimeError("temporary S3 failure")),
    )
    deleted = client.delete(f"/api/v1/products/{product_id}")
    assert deleted.status_code == 204
    with TestingSessionLocal() as db:
        assert db.get(Product, product_id) is None
        assert db.query(ProductImageCleanup).filter_by(object_key=object_key).one()

    monkeypatch.setattr(s3_service, "delete_product_image", lambda key: None)
    with TestingSessionLocal() as db:
        assert ProductService(db).drain_image_cleanup_queue() == 1
        assert db.query(ProductImageCleanup).count() == 0
