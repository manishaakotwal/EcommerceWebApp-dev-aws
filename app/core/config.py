import re
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: Literal["development", "production"] = "development"
    database_url: str
    aws_region: str = "ap-south-1"
    s3_bucket_name: str | None = None
    s3_upload_url_ttl_seconds: int = 300
    s3_download_url_ttl_seconds: int = 900
    s3_max_image_size_bytes: int = 5 * 1024 * 1024
    s3_max_image_pixels: int = 40_000_000
    session_cookie_secure: bool = False
    session_max_age_seconds: int = 604800
    frontend_origin: str = "http://localhost:5173"
    admin_emails: str = ""
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None
    oauth_state_secret: str | None = None

    @field_validator("aws_region", mode="before")
    @classmethod
    def normalize_aws_region(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("AWS_REGION must be an AWS region identifier")
        match = re.search(
            r"\b((?:us-gov|us-iso|us-isob|af|ap|ca|eu|il|me|mx|sa|us|cn)-[a-z0-9-]+-\d+)\s*$",
            value.strip(),
        )
        if match is None:
            raise ValueError("AWS_REGION must end with an identifier such as ap-south-1")
        return match.group(1)

    @property
    def admin_email_set(self) -> set[str]:
        return {email.strip().lower() for email in self.admin_emails.split(",") if email.strip()}

    @property
    def google_auth_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret and self.google_redirect_uri and self.oauth_state_secret)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()