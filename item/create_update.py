from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select, update as sqlalchemy_update

from starlette.exceptions import HTTPException
from starlette.status import HTTP_400_BAD_REQUEST
from starlette.templating import Jinja2Templates
from starlette.responses import RedirectResponse, PlainTextResponse

from db_config.storage_config import async_session
from account.models import User
from options_select.file_img import delete_image_url
from auth_privileged.opt_slc import get_privileged_user, id_and_owner_prv, owner_prv
from options_select.opt_slc import for_id, left_right_first

from .models import Item

templates = Jinja2Templates(directory="templates")


def _selected(form, field="categories") -> list[str]:
    switches = form.getlist("on_off")
    values = [(value or "").strip() for value in form.getlist(field)]

    # Поле cts — это свободный текст, оно не связано с переключателями
    # категорий и должно сохраняться целиком.
    if field != "categories" or not switches:
        selected = values
    else:
        paired = values[: len(switches)]
        selected = [
            value
            for enabled, value in zip(switches, paired)
            if enabled == "1" and value
        ]
        # В форме Item пользователь может добавлять свои категории текстом;
        # у этих полей нет переключателя on_off, поэтому они идут после пар.
        if field == "categories":
            selected.extend(values[len(switches) :])

    clean = list(dict.fromkeys(value for value in selected if value))
    if len(clean) > 50:
        raise HTTPException(400, "Можно указать не более 50 значений")
    if any(len(value) > 30 for value in clean):
        raise HTTPException(400, "Категория не должна превышать 30 символов")
    return clean



async def parent_create(request, model, obj, img):
    basewidth = 800
    template = f"{obj}/create.html"
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        if not prv:
            return RedirectResponse("/privileged/login", status_code=302)
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {})
        form = await request.form()
        title = (form.get("title") or "").strip()
        description = form.get("description") or ""
        file = form.get("file")
        categories = _selected(form)
        if not title:
            raise HTTPException(HTTP_400_BAD_REQUEST, "title required")
        if await left_right_first(session, Item, Item.title, title):
            raise HTTPException(HTTP_400_BAD_REQUEST, "title already registered..!")
        new = model(
            title=title,
            description=description,
            categories=categories,
            owner=prv.id,
            created_at=datetime.now(timezone.utc),
        )
        session.add(new)
        await session.flush()
        if getattr(file, "filename", ""):
            email = await for_id(session, User, prv.id)
            new.file = await img.im_creat(file, email.email, new.id, basewidth)
        await session.commit()
        return RedirectResponse(f"/item/{obj}/details/{new.id}", status_code=302)


async def child_create(request, context, form, model, new, item, re_item):
    template = f"{item}/create.html"
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        if not prv:
            return RedirectResponse("/privileged/login", status_code=302)
        if request.method == "GET":
            obj_list = await owner_prv(session, model, prv)
            if obj_list:
                context["obj_list"] = obj_list
                return templates.TemplateResponse(request, template, context)
            return RedirectResponse(f"/{re_item}/create", status_code=302)
        form = await request.form()
        new.title = (form.get("title") or "").strip()
        new.description = form.get("description") or ""
        new.owner = prv.id
        new.created_at = datetime.now(timezone.utc)
        session.add(new)
        await session.commit()
        return RedirectResponse(f"/item/{item}/details/{new.id}", status_code=302)


async def child_update(request, context, model, id, form, item):
    template = f"{item}/update.html"
    async with async_session() as session:
        i = await id_and_owner_prv(request, session, model, id)
        if not i:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            context["i"] = i
            return templates.TemplateResponse(request, template, context)
        values = {
            "title": (form.get("title") or i.title).strip(),
            "description": form.get("description") or i.description,
            "modified_at": datetime.now(timezone.utc),
        }
        await session.execute(
            sqlalchemy_update(model)
            .where(model.id == id)
            .values(**values)
            .execution_options(synchronize_session="fetch")
        )
        await session.commit()
        return RedirectResponse(f"/item/{item}/details/{id}", status_code=302)


def _plain_values(form, field: str, max_count: int = 50) -> list[str]:
    result = []
    for value in form.getlist(field):
        value = (value or "").strip()
        if value:
            if len(value) > 30:
                raise HTTPException(400, f"Значение поля {field} длиннее 30 символов")
            result.append(value)
    unique = list(dict.fromkeys(result))
    if len(unique) > max_count:
        raise HTTPException(400, f"Для поля {field} допускается не более {max_count} значений")
    return unique

async def child_img_create(
    request,
    parent_model,
    new,
    item,
    re_item,
    image_module,
):
    template = f"{item}/create.html"
    async with async_session() as session:
        privileged_user = await get_privileged_user(request, session)
        if not privileged_user:
            return RedirectResponse("/privileged/login", status_code=302)

        parent_items = await owner_prv(session, parent_model, privileged_user)
        if request.method == "GET":
            if not parent_items:
                return RedirectResponse(f"/{re_item}/create", status_code=302)
            return templates.TemplateResponse(
                request, template, {"obj_item": parent_items}
            )

        form = await request.form()
        title = (form.get("title") or "").strip()
        if not title or len(title) > 30:
            raise HTTPException(400, "Название должно содержать 1–30 символов")
        try:
            parent_id = int(form.get("belongs"))
        except (TypeError, ValueError) as exc:
            raise HTTPException(400, "Выберите родительский объект") from exc

        parent = await session.scalar(
            select(parent_model).where(
                parent_model.id == parent_id,
                parent_model.owner == privileged_user.id,
            )
        )
        if not parent:
            raise HTTPException(403, "Нельзя привязать запись к чужому объекту")

        selected_categories = _selected(form, "categories")
        parent_categories = set(parent.categories or [])
        invalid_categories = set(selected_categories) - parent_categories
        if invalid_categories:
            raise HTTPException(400, "Выбраны категории, которых нет у родительского объекта")
        cts = _plain_values(form, "cts")

        new.title = title
        new.description = form.get("description") or ""
        if len(new.description) > 10_000:
            raise HTTPException(400, "Описание не должно превышать 10 000 символов")
        new.categories = selected_categories
        new.cts = cts
        new.owner = privileged_user.id
        new.products_belongs = parent_id
        new.created_at = datetime.now(timezone.utc)
        session.add(new)
        await session.flush()

        saved_file = None
        try:
            upload = form.get("file")
            if getattr(upload, "filename", ""):
                saved_file = await image_module.im_creat(
                    upload, privileged_user.email, parent_id, new.id, 800
                )
                new.file = saved_file
            await session.commit()
        except Exception:
            await session.rollback()
            delete_image_url(saved_file)
            raise
        return RedirectResponse(f"/item/{item}/details/{new.id}", status_code=302)


async def child_img_update(
    request, form, context, model, id, item, img, amount, price, belongs=None
):
    basewidth = 800
    template = f"{item}/update.html"
    async with async_session() as session:
        i = await id_and_owner_prv(request, session, model, id)
        if not i:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            context["i"] = i
            return templates.TemplateResponse(request, template, context)
        title = (form.get("title") or i.title).strip()
        description = form.get("description") or i.description
        file = form.get("file")
        del_obj = form.get("del_bool")
        values = {
            "title": title,
            "description": description,
            "modified_at": datetime.now(timezone.utc),
        }
        if amount is not None:
            values["amount"] = amount
        if price is not None:
            values["price"] = price
        has_file = getattr(file, "filename", "") not in ("", None)
        if not has_file:
            values["file"] = i.file
            if del_obj and i.file:
                p = Path(f".{i.file}")
                if p.exists():
                    p.unlink()
                values["file"] = None
        else:
            email = await for_id(session, User, i.owner)
            if belongs is not None:
                values["file"] = await img.im_creat(
                    file, email.email, belongs, id, basewidth
                )
            else:
                values["file"] = await img.im_creat(file, email.email, id, basewidth)
        await session.execute(
            sqlalchemy_update(model)
            .where(model.id == id)
            .values(**values)
            .execution_options(synchronize_session="fetch")
        )
        await session.commit()
        return RedirectResponse(f"/item/{item}/details/{id}", status_code=302)
