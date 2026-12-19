import functools

import jwt

from starlette.responses import RedirectResponse

from db_config.settings import settings
from db_config.storage_config import async_session
from options_select.opt_slc import left_right_first
from auth_privileged.opt_slc import get_privileged_user

from .models import User

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM


async def get_token_visited(request):
    token = request.cookies.get("visited")
    if not token:
        return None, None
    try:
        payload = jwt.decode(token, key, algorithms=[algorithm])
    except jwt.InvalidTokenError as err:
        return None, err
    # единая проверка scope с JwtBackend
    if payload.get("scope") != "visited":
        return None, None
    return payload.get("email"), None


async def get_visited_user(request, session):
    email, err = await get_token_visited(request)
    if not email or err:
        return None
    return await left_right_first(session, User, User.email, email)


def on_off_visited():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            email, err = await get_token_visited(request)
            if email and not err:
                return await func(request, *a, **ka)
            return RedirectResponse("/account/login", status_code=302)

        return wrapper

    return decorator


def visited():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            async with async_session() as session:
                user = await get_visited_user(request, session)
            if user:
                return await func(request, *a, **ka)
            return RedirectResponse("/account/login", status_code=302)

        return wrapper

    return decorator


def auth():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            async with async_session() as session:
                if await get_visited_user(request, session):
                    return await func(request, *a, **ka)
                if await get_privileged_user(request, session):
                    return await func(request, *a, **ka)
            return RedirectResponse("/", status_code=302)

        return wrapper

    return decorator
