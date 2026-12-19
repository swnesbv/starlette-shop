from contextlib import asynccontextmanager

import uvicorn

from sqlalchemy import select

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from routes.urls import routes as app_routes

from db_config.storage_config import async_session
from db_config.settings import settings

from item.models import Slider
from account.models import User
from account.middleware import JwtBackend
from account.opt_slc import visited

from auth_privileged.opt_slc import get_privileged_user
from auth_privileged.middleware import PrivilegedBackend
from auth_privileged.auth import PrivilegedMiddleware

from db_startup.db import on_app_startup, on_app_shutdown

templates = Jinja2Templates(directory="templates")


@asynccontextmanager
async def lifespan(app):
    await on_app_startup()
    yield
    await on_app_shutdown()


middleware = [
    Middleware(
        AuthenticationMiddleware,
        backend=JwtBackend(
            key=str(settings.SECRET_KEY), algorithm=settings.JWT_ALGORITHM
        ),
    ),
    Middleware(
        PrivilegedMiddleware,
        backend=PrivilegedBackend(
            key=str(settings.SECRET_KEY), algorithm=settings.JWT_ALGORITHM
        ),
    ),
]


async def homepage(request):
    async with async_session() as session:
        obj_sl = (await session.scalars(select(Slider))).all()
        prv = await get_privileged_user(request, session)
    return templates.TemplateResponse(
        request, "index.html", {"prv": prv, "obj_sl": obj_sl}
    )


@visited()
async def details(request):
    id = request.path_params["id"]
    # защита от UnauthenticatedUser.user_id
    if not request.user.is_authenticated:
        return RedirectResponse("/account/login", status_code=302)
    async with async_session() as session:
        user = (
            await session.scalars(
                select(User).where(User.id == id, User.id == request.user.user_id)
            )
        ).first()
        if not user:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        privileged_user = await get_privileged_user(request, session)
    return templates.TemplateResponse(
        request,
        "auth/details.html",
        {"i": user, "prv": privileged_user},
    )


async def error(request):
    raise RuntimeError("Oh no")


async def not_found(request, exc):
    return templates.TemplateResponse(request, "404.html", {}, status_code=404)


async def server_error(request, exc):
    return templates.TemplateResponse(request, "500.html", {}, status_code=500)


def messages(request):
    msg = request.query_params.get("msg", "")
    return templates.TemplateResponse(request, "messages.html", {"msg": msg})


routes = [
    Route("/", homepage),
    Route("/messages", messages),
    Route("/error", error),
    Route("/details/{id:int}", details),
    Mount("/static", StaticFiles(directory="static"), name="static"),
    *app_routes,
]

app = Starlette(
    debug=settings.DEBUG,
    routes=routes,
    middleware=middleware,
    exception_handlers={404: not_found, 500: server_error},
    lifespan=lifespan,
)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
