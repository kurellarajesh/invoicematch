from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration comes from environment variables prefixed with IMPORT_ (or a local .env file)."""

    django_api_url: str = "http://127.0.0.1:8000/api/v1"
    # Must equal the Django SECRET_KEY: Django signs the JWTs and this service only verifies them.
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    max_upload_bytes: int = 1_000_000
    max_rows: int = 500
    max_concurrency: int = 5
    request_timeout_seconds: float = 15.0

    model_config = SettingsConfigDict(env_file=".env", env_prefix="IMPORT_", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
