from .img import item_img, timestamp_name


async def im_creat(file, email, id, basewidth):
    save_path = f"./static/upload/{email}/item/{id}_tm"
    return await item_img(timestamp_name(), save_path, file, basewidth)
