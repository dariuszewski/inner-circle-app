import os
import sys

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # App meta
    app_title: str = "Inner Circle FastAPI"
    app_version: str = "0.0.1"
    app_description: str = "API for the Inner Circle application."
    app_env: str = "dev"

    # OAuth settings
    secret_key: str = "secretkey"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    verification_token_expire_hours: int = 24

    # Database settings
    database_url: str = "postgresql+asyncpg://ic_user:ic_password@localhost:5432/ic_db"
    test_database_url: str = "sqlite+aiosqlite://"

    # Storage settings
    storage_url: str = "http://storage:8333"
    storage_bucket_profile_pictures: str = "profile-pictures"
    storage_bucket_collections: str = "collections"
    storage_bucket_thumbnails: str = "thumbnails"
    storage_access_key: str = "inner_circle"
    storage_secret_key: str = "inner_circle"
    storage_region: str = "us-east-1"

    # Superuser settings
    superuser_username: str = "admin"
    superuser_email: str = "admin@example.com"
    superuser_password: str = "pass1234"
    create_superuser_on_startup: bool = False

    # Demo user settings
    demo_allowed_days: int = 7

    # CORS settings
    cors_allow_origins: list[str] = ["*"]
    cors_allow_methods: list[str] = ["*"]
    cors_allow_headers: list[str] = ["*"]

    # Media settings
    base_url: str = "http://localhost:8000"
    max_upload_size_bytes: int = 10485760
    max_data_storage_per_user_bytes: int = 1073741824

    # SMTP settings
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_secure: bool = False
    smtp_from_email: str = "noreply@inner-circle.local"
    smtp_from_name: str = "Inner Circle"

    # Logs settings
    log_file: str | None = "requests.log"
    log_max_bytes: int = 1024 * 1024
    log_backup_count: int = 3
    debug: bool = False

    @property
    def is_test_environment(self) -> bool:
        env_name = (os.getenv("APP_ENV") or self.app_env or "").strip().lower()
        return (
            env_name == "test"
            or "PYTEST_CURRENT_TEST" in os.environ
            or "pytest" in sys.modules
        )

    @property
    def effective_database_url(self) -> str:
        if self.is_test_environment:
            return self.test_database_url
        return self.database_url


settings = Settings()
