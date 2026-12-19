import asyncio
import sys

from starlette.responses import RedirectResponse

from config.settings import BASE_DIR
from auth_privileged.opt_slc import privileged

_running = False


async def _run_generator():
    global _running
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            str(BASE_DIR / "generate_sitemap.py"),
            cwd=str(BASE_DIR),
        )
        await proc.wait()  # без зомби-процессов
    finally:
        _running = False


@privileged()
async def all_sitemap(request):
    global _running
    if not _running:
        _running = True
        asyncio.create_task(_run_generator())
    return RedirectResponse(
        "/messages?msg=the request is being processed..", status_code=302
    )
