from datetime import datetime, timedelta, timezone
import os
import random
import re
import xml.etree.ElementTree as ET

import jwt

from sqlalchemy import update as sqlalchemy_update, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from starlette.templating import Jinja2Templates
from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.exceptions import HTTPException
from starlette.status import HTTP_400_BAD_REQUEST

from config.security import hash_password, verify_password
from item.img import img
from account.models import User
from mail.verify import verify_mail

from db_config.settings import settings
from db_config.storage_config import async_session
from options_select.opt_slc import left_right_first
from options_select.file_img import delete_image_url
from auth_privileged.opt_slc import get_privileged_user

from .token import mail_verify, encode_email_verification
from .opt_slc import visited

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM
templates = Jinja2Templates(directory="templates")

# простая валидация email (без новых зависимостей)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_ALLOWED_TAGS = {"svg", "g", "title", "rect"}
_ALLOWED_ATTRS = {
    "width",
    "height",
    "version",
    "xmlns",
    "x",
    "y",
    "fill",
    "stroke",
    "stroke-width",
    "id",
    "display",
}
_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{3,8}$|^[a-zA-Z]+$")


def _validate_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(HTTP_400_BAD_REQUEST, "Некорректный email")
    return email


def _validate_name(name: str) -> str:
    name = (name or "").strip()
    if not name or len(name) > 30:
        raise HTTPException(HTTP_400_BAD_REQUEST, "Имя: 1–30 символов")
    return name


def _sanitize_svg(raw: str) -> str:
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        raise HTTPException(400, "Invalid SVG")

    def clean(el):
        if el.tag.split("}")[-1] not in _ALLOWED_TAGS:
            raise HTTPException(400, "Disallowed SVG tag")
        for k in list(el.attrib):
            if k not in _ALLOWED_ATTRS:
                del el.attrib[k]
            elif k in ("fill", "stroke") and not _COLOR_RE.match(el.attrib[k]):
                del el.attrib[k]
        for child in list(el):
            clean(child)

    clean(root)
    root.set("xmlns", "http://www.w3.org/2000/svg")
    return ET.tostring(root, encoding="unicode")


async def avatar_color(request):
    template = "avatar.html"
    if request.method == "GET":
        colors = [
            "#" + "".join(random.choice("0123456789ABCDEF") for _ in range(6))
            for _ in range(6)
        ]
        return templates.TemplateResponse(request, template, {"i": colors})

    if not request.user.is_authenticated:
        return RedirectResponse("/account/login", status_code=302)
    form = await request.form()
    avatar = form.get("avatar")
    if not avatar:
        raise HTTPException(400, "avatar required")
    svg = _sanitize_svg(str(avatar))
    save_path = f"./static/avatar/{request.user.email}/"
    os.makedirs(save_path, exist_ok=True)
    with open(save_path + "avatar.svg", "w", encoding="utf-8") as f:
        f.write(svg)
    return RedirectResponse(
        "/messages?msg=avatar generated successfully..!", status_code=302
    )


async def user_register(request):
    template = "auth/register.html"
    async with async_session() as session:
        if request.method == "POST":
            form = await request.form()
            name = _validate_name(form.get("name"))
            email = _validate_email(form.get("email"))
            password = form.get("password") or ""
            if len(password) < 8:
                raise HTTPException(HTTP_400_BAD_REQUEST, "Пароль: минимум 8 символов")
            if await left_right_first(session, User, User.name, name):
                raise HTTPException(HTTP_400_BAD_REQUEST, "name already registered..!")
            if await left_right_first(session, User, User.email, email):
                raise HTTPException(HTTP_400_BAD_REQUEST, "email already registered..!")
            new = User(
                name=name,
                email=email,
                password=hash_password(password),
                created_at=datetime.now(timezone.utc),
            )
            session.add(new)
            try:
                await session.commit()
            except IntegrityError:
                await session.rollback()
                raise HTTPException(
                    HTTP_400_BAD_REQUEST, "name/email already registered..!"
                )
            token = await encode_email_verification(email)
            await verify_mail(
                f"Follow the link, confirm your email - {settings.BASE_URL}/account/email-verify?token={token}",
                email,
            )
            return RedirectResponse(
                "/messages?msg=Go to the specified email address..", status_code=302
            )
        return templates.TemplateResponse(request, template, {})


async def user_login(request):
    if request.method == "GET":
        return templates.TemplateResponse(request, "auth/login.html", {})
    async with async_session() as session:
        form = await request.form()
        email = (form.get("email") or "").strip().lower()
        password = form.get("password") or ""
        user = await left_right_first(session, User, User.email, email)
        if not user:
            raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid login")
        if user.privileged:
            return RedirectResponse("/privileged/login", status_code=302)
        if not user.email_verified:
            raise HTTPException(
                401, "Электронная почта не подтверждена. Проверьте свою почту."
            )
        if not verify_password(password, user.password):
            raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid password")
        user.last_login_date = datetime.now(timezone.utc)
        await session.commit()
        now = datetime.now(timezone.utc)
        payload = {
            "user_id": user.id,
            "name": user.name,
            "email": email,
            "exp": now + timedelta(minutes=settings.JWT_EXPIRY_MINUTES),
            "iat": now,
            "scope": "visited",
        }
        token = jwt.encode(payload, key, algorithm=algorithm)
        response = RedirectResponse("/", status_code=302)
        response.set_cookie(
            "visited",
            token,
            path="/",
            httponly=True,
            samesite="lax",
            secure=settings.cookie_secure,
            max_age=settings.JWT_EXPIRY_MINUTES * 60,
        )
        return response


async def user_logout(request):
    if request.method == "GET":
        return templates.TemplateResponse(request, "auth/logout.html", {})
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie("visited", path="/")
    return response


@visited()
async def user_update(request):
    basewidth = 256
    id = request.path_params["id"]
    template = "auth/update.html"
    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
        if not i or request.user.user_id != i.id:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {"i": i})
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
                delete_image_url(i.file)  # S5: безопасное удаление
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


@visited()
async def user_delete(request):
    id = request.path_params["id"]
    template = "auth/delete.html"
    async with async_session() as session:
        if request.user.user_id != id:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        i = await left_right_first(session, User, User.id, id)
        if not i:
            return RedirectResponse("/account/list", status_code=302)
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {})
        await img.del_user(i.email)
        await session.delete(i)
        await session.commit()
        response = RedirectResponse("/account/list", status_code=302)
        response.delete_cookie("visited", path="/")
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


async def user_list(request):
    async with async_session() as session:
        result = (
            await session.scalars(
                select(User).options(
                    selectinload(User.user_item),
                    selectinload(User.user_products),
                    selectinload(User.user_purchases),
                    selectinload(User.user_cmt),
                )
            )
        ).all()
        return templates.TemplateResponse(request, "auth/list.html", {"result": result})


async def user_detail(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
        prv = await get_privileged_user(request, session)
        if i:
            return templates.TemplateResponse(
                request, "auth/details.html", {"i": i, "prv": prv}
            )
        return RedirectResponse("/account/list", status_code=302)
