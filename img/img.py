from datetime import datetime
import os
import shutil
from pathlib import Path, PurePosixPath

import anyio
from PIL import Image
from starlette.exceptions import HTTPException

from config.settings import BASE_DIR
from auth_privileged.opt_slc import get_privileged_user

ALLOWED_EXT = (".png", ".jpg", ".jpeg")


def _write_and_resize(file_path: str, content: bytes, basewidth: int) -> None:
    with open(file_path, "wb") as fle:
        fle.write(content)
    with Image.open(file_path) as fle:
        if fle.size[0] > basewidth:
            wpercent = basewidth / float(fle.size[0])
            hsize = int(float(fle.size[1]) * wpercent)
            fle.resize((basewidth, hsize), Image.Resampling.LANCZOS).save(file_path)


async def item_img(name, save_path, file, basewidth):
    ext = PurePosixPath(file.filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, "Format files: png, jpg, jpeg ..!")
    # защита от выхода за пределы static/upload
    root = (BASE_DIR / "static" / "upload").resolve()
    directory = Path(save_path).resolve()
    if not directory.is_relative_to(root):
        raise HTTPException(400, "Invalid upload path")
    file_path = f"{save_path}/{name}{ext}"
    if Path(file_path).exists():
        raise HTTPException(400, "Error..! File exists..!")
    os.makedirs(save_path, exist_ok=True)
    content = await file.read()
    await anyio.to_thread.run_sync(_write_and_resize, file_path, content, basewidth)
    return file_path.replace(".", "", 1)


async def user_img_creat(file, email, basewidth):
    name = datetime.now().strftime("%d-%m-%y-%H-%M")
    return await item_img(name, f"./static/upload/user/{email}", file, basewidth)


async def del_user(email):
    for i in (
        BASE_DIR / f"static/upload/user/{email}",
        BASE_DIR / f"static/upload/{email}",
    ):
        if Path(i).exists():
            shutil.rmtree(i)


async def img_creat(file, mdl, email, id_fle, basewidth):
    name = datetime.now().strftime("%d-%m-%y-%H-%M")
    save_path = f"./static/upload/{mdl}/{email}/{id_fle}"
    return await item_img(name, save_path, file, basewidth)


async def sl_img_creat(request, session, file, mdl, id_sl, basewidth):
    prv = await get_privileged_user(request, session)
    if prv is None:
        raise HTTPException(403, "Privileged session required")
    name = datetime.now().strftime("%d-%m-%y-%H-%M")
    save_path = f"./static/upload/{mdl}/{prv.id}/{id_sl}"
    return await item_img(name, save_path, file, basewidth)


async def item_img_creat(file, email, id, basewidth):
    name = datetime.now().strftime("%d-%m-%y-%H-%M")
    return await item_img(
        name, f"./static/upload/{email}/item/{id}_tm", file, basewidth
    )


async def rent_img_creat(file, email, tm_id, id, basewidth):
    name = datetime.now().strftime("%d-%m-%y-%H-%M")
    return await item_img(
        name, f"./static/upload/{email}/item/{tm_id}_tm/rent/{id}", file, basewidth
    )


async def service_img_creat(file, email, tm_id, id, basewidth):
    name = datetime.now().strftime("%d-%m-%y-%H-%M")
    return await item_img(
        name, f"./static/upload/{email}/item/{tm_id}_tm/service/{id}", file, basewidth
    )


async def del_tm(email, id):
    directory = BASE_DIR / f"static/upload/{email}/item/{id}_tm"
    if Path(directory).exists():
        shutil.rmtree(directory)


async def del_rent(email, tm_id, id):
    directory = BASE_DIR / f"static/upload/{email}/item/{tm_id}_tm/rent/{id}"
    if Path(directory).exists():
        shutil.rmtree(directory)


async def del_service(email, tm_id, id):
    directory = BASE_DIR / f"static/upload/{email}/item/{tm_id}_tm/service/{id}"
    if Path(directory).exists():
        shutil.rmtree(directory)
