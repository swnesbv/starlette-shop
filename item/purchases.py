import json

from sqlalchemy import select

from starlette.templating import Jinja2Templates
from starlette.responses import JSONResponse, RedirectResponse, PlainTextResponse

from db_config.storage_config import async_session
from account.models import User
from account.opt_slc import visited
from options_select.opt_slc import for_id, purchases_comment, id_and_owner

from .models import Products, Purchases
from .img import img

templates = Jinja2Templates(directory="templates")


async def purchases_create(request):
    id = request.path_params["id"]
    template = "purchases/create.html"
    async with async_session() as session:
        i = await for_id(session, Products, id)
        if not i:
            return PlainTextResponse("none..! products..!", status_code=404)
        if request.method == "GET":
            return templates.TemplateResponse(
                request,
                template,
                {"i": i, "amount_list": i.amount or {}, "price_list": i.price or {}},
            )
        form = await request.form()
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
        payload = {
            "id": i.id,
            "title": i.title,
            "categories": i.categories,
            "cts": i.cts,
            "amount": amount,
            "price": price,
        }
        token = json.dumps(payload, separators=(",", ":"))
        response = RedirectResponse(f"/item/purchases/order/{id}", status_code=302)
        response.set_cookie("purchases", token, path="/", httponly=True, samesite="lax")
        return response


async def get_token_purchases(request):
    token = request.cookies.get("purchases")
    if not token:
        return None
    try:
        return json.loads(token)
    except (ValueError, TypeError):
        return None


async def get_purchases(request):
    return await get_token_purchases(request)


async def purchases_order(request):
    id = request.path_params["id"]
    payload = await get_purchases(request)
    if payload:
        return JSONResponse(payload)
    return RedirectResponse(f"/item/purchases/{id}", status_code=302)


@visited()
async def purchases_delete(request):
    id = request.path_params["id"]
    template = "purchases/delete.html"
    async with async_session() as session:
        i = await id_and_owner(session, Purchases, request.user.user_id, id)
        if not i:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, template, {"i": i})
        email = await for_id(session, User, i.owner)
        await img.del_service(email.email, i.purchases_belongs, id)
        await session.delete(i)
        await session.commit()
        return RedirectResponse("/item/purchases/list", status_code=302)


async def purchases_list(request):
    async with async_session() as session:
        obj_list = (
            await session.scalars(select(Purchases).order_by(Purchases.id))
        ).all()
        return templates.TemplateResponse(
            request, "purchases/list.html", {"obj_list": obj_list}
        )


async def purchases_details(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await for_id(session, Purchases, id)
        if not i:
            return RedirectResponse("/item/purchases/list", status_code=302)
        cmt_list = await purchases_comment(session, id)
        return templates.TemplateResponse(
            request,
            "purchases/details.html",
            {
                "i": i,
                "amount_list": i.amount or {},
                "price_list": i.price or {},
                "cmt_list": cmt_list,
            },
        )
