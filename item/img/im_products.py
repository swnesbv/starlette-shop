from .img import item_img, timestamp_name


async def im_creat(file, email, tm_id, id, basewidth):
    save_path = f"./static/upload/{email}/item/{tm_id}_tm/rent/{id}"
    return await item_img(timestamp_name(), save_path, file, basewidth)
