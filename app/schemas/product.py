from app.models.products import Product
from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    category: str = Field(min_length=2, max_length=50)
    description: str | None = None
    price: float = Field(gt=0, allow_inf_nan=False)
    stock: int = Field(ge=0)


class ProductCreate(ProductBase):
    pass


class ProductReplace(ProductBase):
    pass


class ProductPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    category: str | None = Field(default=None, min_length=2, max_length=50)
    description: str | None = None
    price: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    stock: int | None = Field(default=None, ge=0)


class ProductResponse(ProductBase):
    id: int
    image_url: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ProductListResponse(BaseModel):
    items: list[ProductResponse]
    total: int


class ProductImageUploadRequest(BaseModel):
    content_type: str
    size: int = Field(gt=0)


class ProductImageUploadResponse(BaseModel):
    upload_id: str
    upload_url: str
    object_key: str
    content_type: str
    expires_in: int


class ProductImageConfirmRequest(BaseModel):
    upload_id: str
    object_key: str | None = None


