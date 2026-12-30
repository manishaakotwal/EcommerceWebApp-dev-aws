from pydantic import BaseModel, ConfigDict, Field


class CustomerCredentials(BaseModel):
    email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: str = Field(min_length=8, max_length=128)


class CustomerRegistration(CustomerCredentials):
    name: str = Field(min_length=1, max_length=120)


class CustomerResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str

    model_config = ConfigDict(from_attributes=True)


class SessionResponse(BaseModel):
    customer: CustomerResponse