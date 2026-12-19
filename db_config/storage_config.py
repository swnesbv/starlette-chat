from __future__ import annotations

from typing import Annotated
from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Text
from sqlalchemy.ext.asyncio import AsyncAttrs, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, mapped_column

from db_config.settings import settings

engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
async_session = async_sessionmaker(engine, expire_on_commit=False)


class Base(AsyncAttrs, DeclarativeBase):
    pass


intpk = Annotated[int, mapped_column(primary_key=True, index=True)]
chapter = Annotated[str, mapped_column(String(30), unique=True, index=True)]
affair = Annotated[str | None, mapped_column(Text, nullable=True)]
pictures = Annotated[str | None, mapped_column(String, nullable=True)]
points = Annotated[datetime | None, mapped_column(DateTime, nullable=True)]
# index=True: Postgres не создаёт индексы для FK автоматически
user_fk = Annotated[
    int,
    mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    ),
]
