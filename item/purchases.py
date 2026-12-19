from datetime import datetime, timezone

from sqlalchemy import select

from starlette.templating import Jinja2Templates
from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.exceptions import HTTPException

from db_config.storage_config import async_session
from account.models import User
from account.opt_slc import visited
from auth_privileged.opt_slc import get_privileged_user
from options_select.opt_slc import for_id, purchases_comment, id_and_owner

from .models import Products, Purchases
from .img import img

templates = Jinja2Templates(directory="templates")


def _quantities(form) -> dict:
    out = {}
    for key in ("container", "boxes", "carton", "units"):
        raw = (form.get(f"a_{key}") or "0").strip()
        try:
            value = int(raw)
        except ValueError:
            raise HTTPException(400, "Некорректное количество")
        if value < 0:
            raise HTTPException(400, "Количество не может быть отрицательным")
        out[key] = value
    if not any(out.values()):
        raise HTTPException(400, "Укажите хотя бы одну позицию заказа")
    return out


@visited()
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
        amount = _quantities(form)
        # реальное сохранение покупки; цена берётся из БД, не от клиента
        new = Purchases(
            title=i.title,
            description=i.description,
            file=i.file,
            categories=i.categories,
            cts=i.cts,
            amount=amount,
            price=i.price or {},
            owner=request.user.user_id,
            purchases_belongs=i.products_belongs,
            order_belongs=i.id,
            created_at=datetime.now(timezone.utc),
        )
        session.add(new)
        await session.commit()
        return RedirectResponse(f"/item/purchases/details/{new.id}", status_code=302)


async def purchases_order(request):
    # заказ теперь создаётся в purchases_create; маршрут оставлен для совместимости
    id = request.path_params["id"]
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
        prv = await get_privileged_user(request, session)  # E8
        return templates.TemplateResponse(
            request,
            "purchases/details.html",
            {
                "i": i,
                "prv": prv,
                "amount_list": i.amount or {},
                "price_list": i.price or {},
                "cmt_list": cmt_list,
            },
        )
