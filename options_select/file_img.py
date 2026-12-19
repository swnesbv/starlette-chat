from datetime import datetime

from img.img import item_img


async def img_creat(request, file, mdl, id_fle, basewidth):
    name = datetime.now().strftime("%d-%m-%y-%H-%M")
    save_path = f"./static/upload/{mdl}/{request.user.email}/{id_fle}"
    return await item_img(name, save_path, file, basewidth)
