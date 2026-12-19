from datetime import datetime, timedelta, timezone

import jwt

from sqlalchemy import update as sqlalchemy_update, select

from starlette.exceptions import HTTPException
from starlette.templating import Jinja2Templates
from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.status import HTTP_400_BAD_REQUEST

from config.security import verify_password, get_random_string
from item.img import img
from account.models import User
from mail.verify import verify_mail

from db_config.settings import settings
from db_config.storage_config import async_session
from options_select.opt_slc import left_right_first
from options_select.file_img import delete_image_url

from .token import mail_verify, encode_email_verification
from .models import Privileged
from .opt_slc import (
    privileged,
    get_token_privileged,
    get_privileged_user,
)

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM
templates = Jinja2Templates(directory="templates")


def _validate_name(name: str) -> str:
    name = (name or "").strip()
    if not name or len(name) > 30:
        raise HTTPException(HTTP_400_BAD_REQUEST, "Имя: 1–30 символов")
    return name


async def prv_login(request):
    if request.method == "GET":
        return templates.TemplateResponse(request, "auth/login.html", {})
    async with async_session() as session:
        form = await request.form()
        email = (form.get("email") or "").strip().lower()
        password = form.get("password") or ""
        user = await left_right_first(session, User, User.email, email)
        if not user:
            raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid login")
        if not user.privileged:
            return RedirectResponse("/account/login", status_code=302)
        if not user.email_verified:
            raise HTTPException(
                401, "Электронная почта не подтверждена. Проверьте свою почту."
            )
        if not verify_password(password, user.password):
            raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid password")
        user.last_login_date = datetime.now(timezone.utc)
        old = await left_right_first(session, Privileged, Privileged.prv_in, user.id)
        if old:
            await session.delete(old)
            await session.flush()  # удалить до вставки (unique prv_in)
        prv_key = get_random_string()
        session.add(Privileged(prv_key=prv_key, prv_in=user.id))
        await session.commit()
        now = datetime.now(timezone.utc)
        payload = {
            "prv_key": prv_key,
            "exp": now + timedelta(minutes=settings.JWT_EXPIRY_MINUTES),
            "iat": now,
            "scope": "privileged",
        }
        token = jwt.encode(payload, key, algorithm=algorithm)
        response = RedirectResponse("/", status_code=302)
        response.set_cookie(
            "privileged",
            token,
            path="/",
            httponly=True,
            samesite="lax",
            secure=settings.cookie_secure,
            max_age=settings.JWT_EXPIRY_MINUTES * 60,
        )
        return response


@privileged()
async def prv_logout(request):
    if request.method == "GET":
        return templates.TemplateResponse(request, "auth/logout.html", {})
    prv_key = await get_token_privileged(request)
    async with async_session() as session:
        prv = await left_right_first(session, Privileged, Privileged.prv_key, prv_key)
        if prv:
            await session.delete(prv)
            await session.commit()
    response = RedirectResponse("/", status_code=302)
    response.delete_cookie("privileged", path="/")
    return response


@privileged()
async def prv_update(request):
    basewidth = 256
    id = request.path_params["id"]
    template = "auth/update.html"
    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
        prv = await get_privileged_user(request, session)
        if not i or not prv or prv.id != i.id:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {"i": i, "prv": prv})
        form = await request.form()
        name = _validate_name(form.get("name") or i.name)
        if name != i.name and await left_right_first(session, User, User.name, name):
            raise HTTPException(HTTP_400_BAD_REQUEST, "name already registered..!")
        file = form.get("file")
        del_obj = form.get("del_bool")
        has_file = getattr(file, "filename", "") not in ("", None)
        values = {"name": name, "modified_at": datetime.now(timezone.utc)}
        if not has_file:
            values["file"] = i.file
            if del_obj and i.file:
                delete_image_url(i.file)
                values["file"] = None
        else:
            values["file"] = await img.user_img_creat(file, i.email, basewidth)
        await session.execute(
            sqlalchemy_update(User)
            .where(User.id == id)
            .values(**values)
            .execution_options(synchronize_session="fetch")
        )
        await session.commit()
        return RedirectResponse(f"/account/details/{id}", status_code=302)


@privileged()
async def prv_delete(request):
    id = request.path_params["id"]
    template = "auth/delete.html"
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        if not prv or prv.id != id:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        i = await left_right_first(session, User, User.id, id)
        if not i:
            return RedirectResponse("/account/list", status_code=302)
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {})
        await img.del_user(i.email)
        await session.delete(i)  # Privileged удалится каскадом
        await session.commit()
        response = RedirectResponse("/account/list", status_code=302)
        response.delete_cookie("privileged", path="/")
        return response


async def verify_email(request):
    return await mail_verify(request)


async def resend_email(request):
    template = "auth/resend.html"
    async with async_session() as session:
        if request.method == "POST":
            form = await request.form()
            email = (form.get("email") or "").strip().lower()
            user = await left_right_first(session, User, User.email, email)
            if not user:
                raise HTTPException(401, "Пользователь с таким email не существует!")
            if user.email_verified:
                raise HTTPException(400, "Электронная почта уже проверена!")
            token = await encode_email_verification(email)
            await verify_mail(
                f"Follow the link, confirm your email - {settings.BASE_URL}/account/email-verify?token={token}",
                email,
            )
            return RedirectResponse(
                "/messages?msg=Go to the specified email address..", status_code=302
            )
        return templates.TemplateResponse(request, template, {})


@privileged()
async def prv_list(request):
    async with async_session() as session:
        result = (await session.scalars(select(User))).all()
        return templates.TemplateResponse(request, "auth/list.html", {"result": result})


@privileged()
async def prv_detail(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
        prv = await get_privileged_user(request, session)
        if i:
            return templates.TemplateResponse(
                request, "auth/details.html", {"i": i, "prv": prv}
            )
        return RedirectResponse("/account/list", status_code=302)
