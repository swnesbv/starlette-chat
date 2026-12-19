import subprocess
import sys

from starlette.responses import RedirectResponse

from config.settings import BASE_DIR


async def all_sitemap(request):
    subprocess.Popen(
        [sys.executable, "generate_sitemap.py"],
        cwd=str(BASE_DIR),
    )
    return RedirectResponse(
        "/messages?msg=the request is being processed..", status_code=302
    )
