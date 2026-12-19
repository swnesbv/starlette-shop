import shutil
from pathlib import Path

from config.settings import BASE_DIR


async def id_fle_delete(request):
    # пути приведены в соответствие с реальной раскладкой загрузок
    email = request.user.email
    for directory in (
        BASE_DIR / f"static/upload/user/{email}",
        BASE_DIR / f"static/upload/{email}",
    ):
        if Path(directory).exists():
            shutil.rmtree(directory)
