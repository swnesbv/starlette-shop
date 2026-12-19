import subprocess
import sys

from starlette.responses import RedirectResponse

from config.settings import BASE_DIR
from auth_privileged.opt_slc import privileged


@privileged()
async def all_sitemap(request):
    subprocess.Popen(
        [sys.executable, str(BASE_DIR / "generate_sitemap.py")],
        cwd=str(BASE_DIR),
    )
    return RedirectResponse(
        "/messages?msg=the request is being processed..", status_code=302
    )
