from pathlib import Path

from pydantic import BaseModel
from decouple import config

from strtobool import strtobool
from config.settings import BASE_DIR


class Settings(BaseModel):
    PROJECT_TITLE: str = "Starlette ALL auth"
    PROJECT_VERSION: str = "1.0.0"

    POSTGRES_USER: str = config("POSTGRES_USER", default="postgres")
    POSTGRES_PASSWORD: str = config("POSTGRES_PASSWORD", default="postgres")
    POSTGRES_SERVER: str = config("POSTGRES_SERVER", default="localhost")
    POSTGRES_PORT: str = config("POSTGRES_PORT", default="5432")
    POSTGRES_DB: str = config("POSTGRES_DB", default="shop")

    DATABASE_URL: str = config(
        "DATABASE_URL",
        default=(
            f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
            f"@{POSTGRES_SERVER}:{POSTGRES_PORT}/{POSTGRES_DB}"
        ),
    )

    FROM: str = config("FROM", default="noreply@example.com")
    MAIL_PASSWORD: str = config("MAIL_PASSWORD", default="")
    TO_MAIL: str = config("TO_MAIL", default="admin@example.com")
    SMTP_HOST: str = config("SMTP_HOST", default="smtp.gmail.com")
    SMTP_PORT: int = config("SMTP_PORT", default=587, cast=int)

    SECRET_KEY: str = config("SECRET", default="dev-secret-change-me")
    JWT_ALGORITHM: str = config("JWT_ALGORITHM", default="HS256")
    JWT_EXPIRY_MINUTES: int = config(
        "JWT_EXPIRY_MINUTES", default=60 * 24 * 7, cast=int
    )
    EMAIL_TOKEN_EXPIRY_MINUTES: int = 120

    DEBUG: bool = config("DEBUG", default="false", cast=strtobool)
    ALLOWED_HOSTS: str = config("ALLOWED_HOSTS", default="*")
    BASE_URL: str = config("BASE_URL", default="http://127.0.0.1:8000")
    UPLOAD_FOLDER: str = config("UPLOAD_FOLDER", default="static/upload")
    MAX_UPLOAD_SIZE: int = config("MAX_UPLOAD_SIZE", default=2 * 1024 * 1024, cast=int)

    TIME_FORMAT: str = "%H:%M:%S"
    DATETIME_FORMAT: str = "%Y-%m-%d %H:%M:%S"
    DATE_TIME: str = "%Y-%m-%d:%H:%M"
    DATE_T: str = "%Y-%m-%dT%H:%M"
    DATE: str = "%Y-%m-%d"
    DATE_POINT: str = "%d.%m.%Y"
    DATE_L: str = "%Y-%m-%dT%H-%M"

    @property
    def upload_root(self) -> Path:
        # корень загрузок для безопасного удаления файлов
        return (BASE_DIR / self.UPLOAD_FOLDER).resolve()

    @property
    def cookie_secure(self) -> bool:
        # флаг Secure для cookie при работе по HTTPS
        return self.BASE_URL.startswith("https://")


settings = Settings()
