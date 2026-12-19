import ast
import json

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from starlette.templating import Jinja2Templates
from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.exceptions import HTTPException

from db_config.storage_config import async_session
from account.models import User
from options_select.opt_slc import for_id, item_comment, id_and_owner
from auth_privileged.opt_slc import get_privileged_user, privileged

from .models import Item, Purchases, Products
from .img import im_item, img
from .create_update import parent_create, child_img_update

templates = Jinja2Templates(directory="templates")


def _parse_categories(raw):
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        try:
            data = ast.literal_eval(raw)
        except (ValueError, SyntaxError):
            raise HTTPException(400, "invalid categories")
    if isinstance(data, str):
        data = [data]
    if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
        raise HTTPException(400, "invalid categories")
    return data


@privileged()
async def item_create(request):
    return await parent_create(request, Item, "item", im_item)


@privileged()
async def item_update(request):
    id = request.path_params["id"]
    form = await request.form()
    return await child_img_update(
        request, form, {}, Item, id, "item", im_item, None, None
    )


@privileged()
async def item_delete(request):
    id = request.path_params["id"]
    template = "item/delete.html"
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        i = await id_and_owner(session, Item, prv.id, id)
        if not i:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {"i": i})
        email = await for_id(session, User, i.owner)
        await img.del_tm(email.email, i.id)
        await session.delete(i)
        await session.commit()
        return RedirectResponse("/item/list", status_code=302)


async def item_list(request):
    async with async_session() as session:
        obj_list = (
            await session.scalars(
                select(Item)
                .options(selectinload(Item.item_products))
                .order_by(Item.created_at.desc())
            )
        ).all()
        return templates.TemplateResponse(
            request, "item/list.html", {"obj_list": obj_list}
        )


async def item_details(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await for_id(session, Item, id)
        if not i:
            return RedirectResponse("/item/list", status_code=302)
        cmt_list = await item_comment(session, id)
        prv = await get_privileged_user(request, session)
        all_products = (
            await session.scalars(
                select(Products).where(Products.products_belongs == id)
            )
        ).all()
        all_purchases = (
            await session.scalars(
                select(Purchases).where(Purchases.purchases_belongs == id)
            )
        ).all()
        return templates.TemplateResponse(
            request,
            "item/details.html",
            {
                "i": i,
                "prv": prv,
                "cmt_list": cmt_list,
                "all_products": all_products,
                "all_purchases": all_purchases,
            },
        )


async def search(request):
    query = request.query_params.get("query", "").strip()
    async with async_session() as session:
        if query:
            search_title = (
                await session.scalars(
                    select(Item).where(Item.title.ilike(f"%{query}%"))
                )
            ).all()
        else:
            search_title = []
        return templates.TemplateResponse(
            request, "item/search.html", {"search_title": search_title}
        )


async def item_categories(request):
    async with async_session() as session:
        if request.method == "GET":
            output = _parse_categories(request.path_params["cts"])
            obj_list = (
                await session.scalars(
                    select(Item)
                    .options(selectinload(Item.item_products))
                    .where(Item.categories.contains(output))
                )
            ).all()
            result = (await session.scalars(select(Item.categories))).all()
            obj = []
            for x in result:
                if x:
                    obj.extend(x)
            obj_unique = list(dict.fromkeys(obj))
            return templates.TemplateResponse(
                request,
                "item/categories.html",
                {"obj_list": obj_list, "obj_unique": obj_unique},
            )
        form = await request.form()
        on_off = form.getlist("on_off")
        cts = form.getlist("categories")
        params = [d for c, d in zip(on_off, cts) if c == "1"]
        return RedirectResponse(f"/item/item/categories/{params}", status_code=302)
