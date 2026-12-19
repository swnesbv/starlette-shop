import shutil
from pathlib import Path

from config.settings import BASE_DIR
from options_select.file_img import save_image, timestamp_name
from auth_privileged.opt_slc import get_privileged_user


async def img_creat(file, mdl, email, id_fle, basewidth):
    save_path = f"./static/upload/{mdl}/{email}/{id_fle}"
    return await save_image(file, save_path, timestamp_name(), basewidth)


async def sl_img_creat(request, session, file, mdl, id_sl, basewidth):
    prv = await get_privileged_user(request, session)
    if not prv:
        from starlette.exceptions import HTTPException

        raise HTTPException(status_code=403, detail="not privileged")
    save_path = f"./static/upload/{mdl}/{prv}/{id_sl}"
    return await save_image(file, save_path, timestamp_name(), basewidth)


async def item_img(name, save_path, file, basewidth):
    return await save_image(file, save_path, name, basewidth)


async def user_img_creat(file, email, basewidth):
    return await item_img(
        timestamp_name(), f"./static/upload/user/{email}", file, basewidth
    )


async def item_img_creat(file, email, id, basewidth):
    return await item_img(
        timestamp_name(), f"./static/upload/{email}/item/{id}_tm", file, basewidth
    )


async def rent_img_creat(file, email, tm_id, id, basewidth):
    return await item_img(
        timestamp_name(),
        f"./static/upload/{email}/item/{tm_id}_tm/rent/{id}",
        file,
        basewidth,
    )


async def service_img_creat(file, email, tm_id, id, basewidth):
    return await item_img(
        timestamp_name(),
        f"./static/upload/{email}/item/{tm_id}_tm/service/{id}",
        file,
        basewidth,
    )


async def del_user(email):
    for directory in (
        BASE_DIR / f"static/upload/user/{email}",
        BASE_DIR / f"static/upload/{email}",
    ):
        if Path(directory).exists():
            shutil.rmtree(directory)


async def del_tm(email, id):
    directory = BASE_DIR / f"static/upload/{email}/item/{id}_tm"
    if Path(directory).exists():
        shutil.rmtree(directory)


async def del_rent(email, tm_id, id):
    directory = BASE_DIR / f"static/upload/{email}/item/{tm_id}_tm/rent/{id}"
    if Path(directory).exists():
        shutil.rmtree(directory)


async def del_service(email, tm_id, id):
    directory = BASE_DIR / f"static/upload/{email}/item/{tm_id}_tm/service/{id}"
    if Path(directory).exists():
        shutil.rmtree(directory)
