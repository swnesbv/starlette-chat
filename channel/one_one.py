from datetime import datetime

from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.templating import Jinja2Templates

from db_config.storage_config import async_session
from account.opt_slc import auth, get_actor_id
from options_select.opt_slc import id_and_owner
from auth_privileged.opt_slc import get_privileged_user

from .models import OneOneChat
from .opt_slc import one_one_select, one_one_group

templates = Jinja2Templates(directory="templates")


@auth()
async def one_one_details(request):
    ref_num = request.path_params["ref_num"]
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        actor = await get_actor_id(request, session)
        user = await one_one_select(session, ref_num, actor) if actor else None
        if not user:
            return RedirectResponse("/", status_code=302)
        obj_list = await one_one_group(session, ref_num)
    return templates.TemplateResponse(
        request,
        "one_one/details.html",
        {"prv": prv, "ref_num": ref_num, "user": user, "obj_list": obj_list},
    )


@auth()
async def one_one_update(request):
    id = request.path_params["id"]
    ref_num = request.path_params["ref_num"]

    async with async_session() as session:
        actor = await get_actor_id(request, session)
        i = await id_and_owner(session, OneOneChat, actor, id)
        if i is None:
            return PlainTextResponse("this is not your message..!", status_code=403)
        if request.method == "GET":
            return templates.TemplateResponse(request, "one_one/update.html", {"i": i})

        form = await request.form()
        message = form.get("message")
        if message:
            i.message = message
            i.modified_at = datetime.now()
            await session.commit()

    return RedirectResponse(f"/chat/user/{ref_num}", status_code=302)


@auth()
async def one_one_delete(request):
    id = request.path_params["id"]

    async with async_session() as session:
        actor = await get_actor_id(request, session)
        i = await id_and_owner(session, OneOneChat, actor, id)
        if i is None:
            return PlainTextResponse("this is not your message..!", status_code=403)
        if request.method == "GET":
            return templates.TemplateResponse(request, "one_one/delete.html", {"i": i})

        await session.delete(i)
        await session.commit()

    return RedirectResponse("/", status_code=302)
