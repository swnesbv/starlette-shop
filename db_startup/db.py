from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from config.security import hash_password, get_random_string

from account.models import User
from auth_privileged.models import Privileged
from item.models import Slider
from comment.models import Comment

from db_config.storage_config import Base, engine, async_session


async def on_app_startup() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        if await session.scalar(select(User.id).limit(1)):
            return  # сид уже выполнен

        password_hash = hash_password("password")
        now = datetime.now(timezone.utc)
        session.add_all(
            [
                User(
                    name="one",
                    email="one@example.com",
                    password=password_hash,
                    is_admin=True,
                    is_active=True,
                    privileged=True,
                    email_verified=True,
                    created_at=now,
                ),
                User(
                    name="two",
                    email="two@example.com",
                    password=password_hash,
                    is_admin=False,
                    is_active=True,
                    privileged=True,
                    email_verified=True,
                    created_at=now,
                ),
                User(
                    name="three",
                    email="three@example.com",
                    password=password_hash,
                    is_admin=False,
                    is_active=True,
                    email_verified=True,
                    created_at=now,
                ),
                User(
                    name="four",
                    email="four@example.com",
                    password=password_hash,
                    is_admin=False,
                    is_active=True,
                    email_verified=True,
                    created_at=now,
                ),
                Privileged(prv_key=get_random_string(), prv_in=1),
                Slider(),  # без явного id, чтобы не ломать sequence
            ]
        )
        await session.commit()


async def on_app_shutdown() -> None:
    await engine.dispose()