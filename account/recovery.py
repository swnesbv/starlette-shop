from starlette.exceptions import HTTPException
from starlette.templating import Jinja2Templates
from starlette.responses import Response, RedirectResponse

from config.security import hash_password
from mail.verify import verify_mail
from db_config.storage_config import async_session
from db_config.settings import settings
from options_select.opt_slc import left_right_first

from .models import User
from .token import encode_reset_password, decode_reset_password

templates = Jinja2Templates(directory="templates")


async def reset_password(request):
    template = "auth/reset-password.html"
    async with async_session() as session:
        if request.method == "POST":
            form = await request.form()
            email = (form.get("email") or "").strip().lower()
            if not email:
                raise HTTPException(400, "email required")
            user = await left_right_first(session, User, User.email, email)
            # нейтральный ответ — не раскрываем существование аккаунта
            if user:
                token = await encode_reset_password(email)
                await verify_mail(
                    f"Follow the link, confirm your email - {settings.BASE_URL}/account/reset-password-confirm?token={token}",
                    email,
                )
            return Response("Ok..! Link to password recovery. Check email")
        return templates.TemplateResponse(request, template, {})


async def reset_password_verification(request):
    async with async_session() as session:
        email = await decode_reset_password(request)
        user = await left_right_first(session, User, User.email, email)
        if not user:
            raise HTTPException(
                401, "Недействительный пользователь..! Создайте учетную запись"
            )
        form = await request.form()
        password = form.get("password") or ""
        if len(password) < 8:
            raise HTTPException(400, "Пароль: минимум 8 символов")
        user.password = hash_password(password)
        # письмо подтверждает владение почтой — активируем аккаунт
        user.email_verified = True
        user.is_active = True
        await session.commit()


async def reset_password_confirm(request):
    template = "auth/reset-password-confirm.html"
    if request.method == "GET":
        return templates.TemplateResponse(request, template, {})
    await reset_password_verification(request)
    return RedirectResponse("/account/login", status_code=302)
