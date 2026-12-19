import json
from urllib.parse import quote

from sqlalchemy import select

from starlette.templating import Jinja2Templates
from starlette.responses import RedirectResponse, PlainTextResponse

from db_config.storage_config import async_session
from account.models import User
from auth_privileged.opt_slc import privileged, id_and_owner_prv, token_privileged
from options_select.opt_slc import for_id, products_comment

from .create_update import child_img_create, child_img_update
from .img import im_products, img
from .models import Item, Products
from .item import _parse_categories

templates = Jinja2Templates(directory="templates")


def _amount_price(form):
    amount = {
        "container": form.get("a_container"),
        "boxes": form.get("a_boxes"),
        "carton": form.get("a_carton"),
        "units": form.get("a_units"),
    }
    price = {
        "container": form.get("p_container"),
        "boxes": form.get("p_boxes"),
        "carton": form.get("p_carton"),
        "units": form.get("p_units"),
    }
    return amount, price


@privileged()
async def products_create(request):
    if request.method == "POST":
        form = await request.form()
        amount, price = _amount_price(form)
        new = Products(amount=amount, price=price)
    else:
        new = Products()
    # сигнатура (6 аргументов)
    return await child_img_create(request, Item, new, "products", "item", im_products)


@privileged()
async def products_update(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await id_and_owner_prv(request, session, Products, id)
        if not i:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        belongs = i.products_belongs
        context = {"amount_list": i.amount or {}, "price_list": i.price or {}}
    form = await request.form() if request.method == "POST" else None
    amount, price = _amount_price(form) if form is not None else (None, None)
    return await child_img_update(
        request,
        form,
        context,
        Products,
        id,
        "products",
        im_products,
        amount,
        price,
        belongs=belongs,
    )


@privileged()
async def products_delete(request):
    id = request.path_params["id"]
    template = "products/delete.html"
    async with async_session() as session:
        i = await id_and_owner_prv(request, session, Products, id)
        if not i:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {"i": i})
        email = await for_id(session, User, i.owner)
        await img.del_rent(email.email, i.products_belongs, id)
        await session.delete(i)
        await session.commit()
        return RedirectResponse("/item/products/list", status_code=302)


async def products_list(request):
    async with async_session() as session:
        obj_list = (
            await session.scalars(select(Products).order_by(Products.id.desc()))
        ).all()
        return templates.TemplateResponse(
            request, "products/list.html", {"obj_list": obj_list}
        )


async def products_list_prv(request):
    async with async_session() as session:
        obj_list = await token_privileged(request, session, Products)
        if obj_list:
            return templates.TemplateResponse(
                request, "products/list_prv.html", {"obj_list": obj_list}
            )
        return RedirectResponse("/privileged/login", status_code=302)


async def products_details(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await for_id(session, Products, id)
        if not i:
            return RedirectResponse("/item/products/list", status_code=302)
        cmt_list = await products_comment(session, id)
        return templates.TemplateResponse(
            request,
            "products/details.html",
            {
                "i": i,
                "amount_list": i.amount or {},
                "price_list": i.price or {},
                "cmt_list": cmt_list,
            },
        )


async def products_cts(request):
    async with async_session() as session:
        if request.method == "GET":
            output = _parse_categories(request.path_params["cts"])
            obj_list = (
                await session.scalars(
                    select(Products).where(Products.cts.contains(output))
                )
            ).all()
            result = (await session.scalars(select(Products.cts))).all()
            obj = []
            for x in result:
                if x:
                    obj.extend(x)
            obj_unique = list(dict.fromkeys(obj))
            return templates.TemplateResponse(
                request,
                "products/cts.html",
                {"obj_list": obj_list, "obj_unique": obj_unique},
            )
        form = await request.form()
        on_off = form.getlist("on_off")
        cts = form.getlist("categories")
        params = [d for c, d in zip(on_off, cts) if c == "1"]
        # корректное кодирование списка в URL
        encoded = quote(json.dumps(params, ensure_ascii=False))
        return RedirectResponse(f"/item/products/cts/{encoded}", status_code=302)
