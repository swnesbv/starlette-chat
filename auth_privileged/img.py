from datetime import datetime
import shutil
from pathlib import Path

from config.settings import BASE_DIR
from img.img import item_img  # единая реализация вместо дубликата


async def img_creat(request, file, mdl, id_fle, basewidth):
    name = datetime.now().strftime("%d-%m-%y-%H-%M")
    save_path = f"./static/upload/{mdl}/{request.user.email}/{id_fle}"
    return await item_img(name, save_path, file, basewidth)


async def id_fle_delete(request):
    for i in (
        BASE_DIR / f"static/upload/user/{request.user.email}",
        BASE_DIR / f"static/upload/item/{request.user.email}",
        BASE_DIR / f"static/upload/rent/{request.user.email}",
        BASE_DIR / f"static/upload/service/{request.user.email}",
    ):
        if Path(i).exists():
            shutil.rmtree(i)
