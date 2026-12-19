from __future__ import annotations

from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from db_config.storage_config import Base, intpk


class Privileged(Base):
    __tablename__ = "privileged"

    id: Mapped[intpk]
    prv_key: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    # FK + unique — одна сессия на пользователя, каскадное удаление
    prv_in: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    def __str__(self):
        return str(self.prv_key)
