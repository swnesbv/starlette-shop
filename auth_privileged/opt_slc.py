import functools

import jwt

from sqlalchemy import select

from starlette.responses import RedirectResponse

from db_config.settings import settings
from db_config.storage_config import async_session
from account.models import User
from config.security import get_random_string  # noqa: F401  (ре-экспорт)

from .models import Privileged

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM


async def get_token_privileged(request):
    token = request.cookies.get("privileged")
    if not token:
        return None
    try:
        payload = jwt.decode(token, key, algorithms=[algorithm])
    except jwt.InvalidTokenError:
        return None
    return payload.get("prv_key")


async def get_privileged(request, session):
    token = await get_token_privileged(request)
    if not token:
        return None
    return (
        await session.scalars(select(Privileged).where(Privileged.prv_key == token))
    ).first()


async def get_privileged_user(request, session):
    prv = await get_privileged(request, session)
    if not prv:
        return None
    return (
        await session.scalars(
            select(User).where(User.id == prv.prv_in, User.privileged.is_(True))
        )
    ).first()


async def token_privileged(request, session, model):
    prv = await get_privileged_user(request, session)
    if not prv:
        return []
    return (await session.scalars(select(model).where(model.owner == prv.id))).all()


async def get_owner_prv(request, session, model):
    prv = await get_privileged_user(request, session)
    if not prv:
        return []
    return (await session.scalars(select(model).where(model.owner == prv.id))).all()


async def id_and_owner_prv(request, session, model, id):
    prv = await get_privileged_user(request, session)
    if not prv:
        return None
    return (
        await session.scalars(
            select(model).where(model.id == id, model.owner == prv.id)
        )
    ).first()


async def owner_prv(session, model, prv):
    if not prv:
        return []
    return (await session.scalars(select(model).where(model.owner == prv.id))).all()


def privileged():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            async with async_session() as session:
                user = await get_privileged_user(request, session)
            if user:
                return await func(request, *a, **ka)
            return RedirectResponse("/privileged/login", status_code=302)

        return wrapper

    return decorator
