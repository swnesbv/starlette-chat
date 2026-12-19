from pydantic import BaseModel
from decouple import config
from sqlalchemy import URL

from strtobool import strtobool


class Settings(BaseModel):
    PROJECT_TITLE: str = "Starlette ALL auth"
    PROJECT_VERSION: str = "1.0.0"

    POSTGRES_USER: str = config("POSTGRES_USER", default="postgres")
    POSTGRES_PASSWORD: str = config("POSTGRES_PASSWORD", default="change-me")
    POSTGRES_SERVER: str = config("POSTGRES_SERVER", default="localhost")
    POSTGRES_PORT: int = config("POSTGRES_PORT", default=5432, cast=int)
    POSTGRES_DB: str = config("POSTGRES_DB", default="chat")

    # URL.create экранирует спецсимволы пароля; +asyncpg явно (в 2.1 дефолт — psycopg)
    DATABASE_URL: str = URL.create(
        "postgresql+asyncpg",
        username=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        host=POSTGRES_SERVER,
        port=POSTGRES_PORT,
        database=POSTGRES_DB,
    ).render_as_string(hide_password=False)

    FROM: str = config("FROM", default="me")
    MAIL_PASSWORD: str = config("MAIL_PASSWORD", default="")
    TO_MAIL: str = config("TO_MAIL", default="")
    MAIL_SERVER: str = config("MAIL_SERVER", default="smtp.gmail.com")
    MAIL_PORT: int = config("MAIL_PORT", default=587, cast=int)

    SECRET_KEY: str = config("SECRET", default="change-me")
    ALGORITHM: str = "HS256"

    DEBUG: bool = bool(strtobool(config("DEBUG", default="False")))
    ALLOWED_HOSTS: str = config("ALLOWED_HOSTS", default="*")

    JWT_ALGORITHM: str = config("JWT_ALGORITHM", default="HS256")
    EMAIL_TOKEN_EXPIRY_MINUTES: int = 120
    SESSION_EXPIRY_DAYS: int = 7

    UPLOAD_FOLDER: str = config("UPLOAD_FOLDER", default="img")

    TIME_FORMAT: str = "%H:%M:%S"
    DATETIME_FORMAT: str = "%Y-%m-%d %H:%M:%S"
    DATE_TIME: str = "%Y-%m-%d:%H:%M"
    DATE_T: str = "%Y-%m-%dT%H:%M"
    DATE: str = "%Y-%m-%d"
    DATE_POINT: str = "%d.%m.%Y"
    DATE_L: str = "%Y-%m-%dT%H-%M"


settings = Settings()

if not settings.DEBUG and settings.SECRET_KEY in ("", "change-me"):
    raise RuntimeError("Задайте SECRET в .env (не 'change-me') при DEBUG=False")