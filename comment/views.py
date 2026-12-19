from datetime import datetime, timezone

from sqlalchemy import update as sqlalchemy_update, select

from starlette.templating import Jinja2Templates
from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.exceptions import HTTPException

from account.models import User
from account.opt_slc import auth
from db_config.storage_config import async_session
from auth_privileged.opt_slc import get_privileged_user
from options_select.opt_slc import for_id
from item.models import Item, Products, Purchases

from .models import Comment

templates = Jinja2Templates(directory="templates")

_PARENT_MODEL = {"item": Item, "products": Products, "purchases": Purchases}


async def _owner_id(request, session):
    if request.user.is_authenticated:
        return request.user.user_id
    prv = await get_privileged_user(request, session)
    return prv.id if prv else None


async def cmt_child_create(request, new, id, item):
    template = "comment/create.html"
    async with async_session() as session:
        owner = await _owner_id(request, session)
        if owner is None:
            return RedirectResponse("/account/login", status_code=302)
        # проверяем существование родителя до вставки (иначе IntegrityError)
        if await for_id(session, _PARENT_MODEL[item], id) is None:
            raise HTTPException(404, "Объект не найден")
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {})
        form = await request.form()
        opinion = (form.get("opinion") or "").strip()
        if not opinion:
            raise HTTPException(400, "opinion required")
        new.opinion = opinion
        new.owner = owner
        new.created_at = datetime.now(timezone.utc)
        session.add(new)
        await session.flush()
        u = await for_id(session, User, owner)
        if u:
            new.user_on = {"name": u.name, "email": u.email}
        await session.commit()
        return RedirectResponse(f"/item/{item}/details/{id}", status_code=302)


@auth()
async def cmt_item_create(request):
    id = request.path_params["id"]
    return await cmt_child_create(request, Comment(cmt_item_id=id), id, "item")


@auth()
async def cmt_products_create(request):
    id = request.path_params["id"]
    return await cmt_child_create(request, Comment(cmt_products_id=id), id, "products")


@auth()
async def cmt_purchases_create(request):
    id = request.path_params["id"]
    return await cmt_child_create(
        request, Comment(cmt_purchases_id=id), id, "purchases"
    )


async def in_comment(request, session, id):
    owner = await _owner_id(request, session)
    if owner is None:
        return None
    return (
        await session.scalars(
            select(Comment).where(Comment.id == id, Comment.owner == owner)
        )
    ).first()


async def cmt_child_update(request, id, cmt_i_id, item):
    template = "comment/update.html"
    if cmt_i_id is None:
        return RedirectResponse("/", status_code=302)
    async with async_session() as session:
        i = await in_comment(request, session, id)
        if not i:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {"i": i})
        form = await request.form()
        opinion = (form.get("opinion") or "").strip()
        if not opinion:
            raise HTTPException(400, "opinion required")
        await session.execute(
            sqlalchemy_update(Comment)
            .where(Comment.id == id)
            .values(opinion=opinion, modified_at=datetime.now(timezone.utc))
            .execution_options(synchronize_session="fetch")
        )
        await session.commit()
        return RedirectResponse(f"/item/{item}/details/{cmt_i_id}", status_code=302)


@auth()
async def cmt_item_update(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await for_id(session, Comment, id)
        if not i:
            return RedirectResponse("/", status_code=302)
        return await cmt_child_update(request, id, i.cmt_item_id, "item")


@auth()
async def cmt_products_update(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await for_id(session, Comment, id)
        if not i:
            return RedirectResponse("/", status_code=302)
        return await cmt_child_update(request, id, i.cmt_products_id, "products")


@auth()
async def cmt_purchases_update(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await for_id(session, Comment, id)
        if not i:
            return RedirectResponse("/", status_code=302)
        return await cmt_child_update(request, id, i.cmt_purchases_id, "purchases")


@auth()
async def cmt_delete(request):
    id = request.path_params["id"]
    template = "comment/delete.html"
    async with async_session() as session:
        i = await in_comment(request, session, id)
        if not i:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {"detail": i})
        await session.delete(i)
        await session.commit()
        return RedirectResponse("/", status_code=302)
