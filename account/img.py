import shutil
from pathlib import Path

from config.settings import BASE_DIR
from options_select.file_img import img_creat, save_image, timestamp_name


async def id_fle_delete(request):
    for mdl in ("user", "item", "rent", "service"):
        directory = BASE_DIR / f"static/upload/{mdl}/{request.user.email}"
        if Path(directory).exists():
            shutil.rmtree(directory)
