from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import anyio
from PIL import Image

from starlette.exceptions import HTTPException

from config.settings import BASE_DIR
from db_config.settings import settings

ALLOWED_EXT = (".png", ".jpg", ".jpeg")


def timestamp_name() -> str:
    return datetime.now(timezone.utc).strftime("%d-%m-%y-%H-%M-%S")


def _write_and_resize(data: bytes, file_path: str, ext: str, basewidth: int) -> None:
    with open(file_path, "wb") as fle:
        fle.write(data)
    with Image.open(file_path) as img:
        img.load()
        if ext in (".jpg", ".jpeg") and img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        wpercent = basewidth / float(img.size[0])
        hsize = int(float(img.size[1]) * wpercent)
        img.resize((basewidth, hsize), Image.Resampling.LANCZOS).save(file_path)


async def save_image(file, save_path: str, name: str, basewidth: int) -> str:
    ext = PurePosixPath(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail="Format files: png, jpg, jpeg ..!")
    file_path = f"{save_path}/{name}{ext}"
    if Path(file_path).exists():
        raise HTTPException(status_code=400, detail="Error..! File exists..!")
    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=400, detail="File too large..!")
    os.makedirs(save_path, exist_ok=True)
    await anyio.to_thread.run_sync(_write_and_resize, data, file_path, ext, basewidth)
    return file_path.replace(".", "", 1)


async def img_creat(request, file, mdl, id_fle, basewidth):
    user = request.user.email
    save_path = f"./static/upload/{mdl}/{user}/{id_fle}"
    return await save_image(file, save_path, timestamp_name(), basewidth)


def delete_image_url(image_url: str | None) -> None:
    """Удаляет только загруженный файл внутри настроенного UPLOAD_FOLDER."""
    if not image_url or not image_url.startswith("/") or image_url.startswith("//"):
        return
    candidate = (BASE_DIR / image_url.lstrip("/")).resolve()
    root = settings.upload_root.resolve()
    if root not in candidate.parents:
        return
    candidate.unlink(missing_ok=True)
