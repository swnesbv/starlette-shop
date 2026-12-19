from __future__ import annotations

import io
import os
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import anyio
from PIL import Image, UnidentifiedImageError

from starlette.exceptions import HTTPException

from config.settings import BASE_DIR
from db_config.settings import settings

ALLOWED_EXT = (".png", ".jpg", ".jpeg")


def timestamp_name() -> str:
    # микросекунды — нет коллизий в пределах одной секунды
    return datetime.now(timezone.utc).strftime("%d-%m-%y-%H-%M-%S-%f")


def _resize_bytes(data: bytes, ext: str, basewidth: int) -> bytes:
    with Image.open(io.BytesIO(data)) as img:
        img.load()
        if ext in (".jpg", ".jpeg") and img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        w, h = img.size
        if not w:
            raise ValueError("empty image")
        hsize = int(h * basewidth / w)
        out = img.resize((basewidth, hsize), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        out.save(buf, format="JPEG" if ext in (".jpg", ".jpeg") else "PNG")
        return buf.getvalue()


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
    try:
        resized = await anyio.to_thread.run_sync(_resize_bytes, data, ext, basewidth)
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid image..!")
    os.makedirs(save_path, exist_ok=True)
    await anyio.to_thread.run_sync(Path(file_path).write_bytes, resized)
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
    root = settings.upload_root  # свойство добавлено в Settings
    if root not in candidate.parents:
        return
    candidate.unlink(missing_ok=True)
