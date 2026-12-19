import asyncio
import sys

from starlette.responses import RedirectResponse

from account.opt_slc import auth
from config.settings import BASE_DIR

_tasks: set = set()


async def _run_generator():
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "generate_sitemap.py", cwd=str(BASE_DIR)
    )
    await proc.wait()  # процесс дожинается — без зомби


@auth()  # ИСПРАВЛЕНО: запуск краулера только для авторизованных (анти-DoS)
async def all_sitemap(request):
    task = asyncio.create_task(_run_generator())
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return RedirectResponse(
        "/messages?msg=the request is being processed..", status_code=302
    )
