from pathlib import Path
import shutil

from sqlalchemy import func, select

from comment.models import Comment
from config.settings import BASE_DIR


async def all_total(session, model):
    return await session.scalar(select(func.count(model.id)))


async def for_in(session, model):
    return (await session.scalars(select(model))).all()


async def for_id(session, model, id):
    return await session.get(model, id)


async def left_right_first(session, model, left, right):
    return (await session.scalars(select(model).where(left == right))).first()


async def left_right_all(session, model, left, right):
    return (await session.scalars(select(model).where(left == right))).all()


async def id_and_owner(session, model, owner, id):
    return (
        await session.scalars(select(model).where(model.id == id, model.owner == owner))
    ).first()


async def owner_request(session, model, owner):
    return (await session.scalars(select(model).where(model.owner == owner))).all()


async def item_comment(session, id):
    return (
        await session.scalars(
            select(Comment)
            .where(Comment.cmt_item_id == id)
            .order_by(Comment.created_at.desc())
        )
    ).all()


async def products_comment(session, id):
    return (
        await session.scalars(
            select(Comment)
            .where(Comment.cmt_products_id == id)
            .order_by(Comment.created_at.desc())
        )
    ).all()


async def purchases_comment(session, id):
    return (
        await session.scalars(
            select(Comment)
            .where(Comment.cmt_purchases_id == id)
            .order_by(Comment.created_at.desc())
        )
    ).all()


async def id_fle_delete(request, mdl, id_fle):
    directory = BASE_DIR / f"static/upload/{mdl}/{request.user.email}/{id_fle}"
    if Path(directory).exists():
        shutil.rmtree(directory)
