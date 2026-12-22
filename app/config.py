from typing import Any
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database
    DB_DRIVER: str
    DB_USER: str
    DB_PASSWORD: str
    DB_HOST: str
    DB_PORT: int
    DB_NAME: str

    # Auth & OAuth
    SECRET_KEY: str
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    SESSION_COOKIE_NAME: str = "__Host-inoqr_session_id"

    @property
    def session_cookie_name(self) -> str:
        # __Host- requires Secure=True; strip it only for local HTTP dev
        if self.DEBUG and self.SESSION_COOKIE_NAME.startswith("__Host-"):
            return self.SESSION_COOKIE_NAME.removeprefix("__Host-")
        return self.SESSION_COOKIE_NAME

    @property
    def session_cookie_secure(self) -> bool:
        return not self.DEBUG

    @property
    def session_cookie_samesite(self) -> str:
        return "lax" if self.DEBUG else "none"

    # Object Storage (S3-compatible: RustFS / R2 / S3)
    S3_ENDPOINT_URL: str = "http://127.0.0.1:9000"
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = ""
    S3_BUCKET: str = "inoqr-logos"
    S3_REGION: str = "ap-south-1"

    # Frontend & App
    FRONTEND_URL: str = "http://127.0.0.1:8000"
    API_BASE_URL: str = "http://127.0.0.1:8000"
    DEBUG: bool = False

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


config = Settings()
