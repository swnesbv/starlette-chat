from datetime import datetime

from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.templating import Jinja2Templates

from db_config.storage_config import async_session
from account.opt_slc import auth, get_actor_id
from options_select.opt_slc import for_in, id_and_owner
from auth_privileged.opt_slc import get_privileged_user

from .models import MessageGroup, OneChat
from .opt_slc import group_fernet, decrypt_message

templates = Jinja2Templates(directory="templates")


@auth()
async def all_chat(request):
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        result = await for_in(session, OneChat)
    return templates.TemplateResponse(
        request, "chat/chat.html", {"result": result, "prv": prv}
    )


@auth()
async def chat_update(request):
    id = request.path_params["id"]
    id_group = request.path_params["id_group"]

    async with async_session() as session:
        actor = await get_actor_id(request, session)
        i = await id_and_owner(session, MessageGroup, actor, id)
        if i is None:
            return PlainTextResponse("this is not your message..!", status_code=403)
        if request.method == "GET":
            # ИСПРАВЛЕНО: в форму — расшифрованный текст, а не Fernet-токен
            f = group_fernet(i.id_group)
            return templates.TemplateResponse(
                request,
                "chat/update.html",
                {"i": i, "message": decrypt_message(f, i.message)},
            )

        form = await request.form()
        message = form.get("message")
        if message:
            f = group_fernet(i.id_group)
            i.message = f.encrypt(message.encode("utf-8")).decode("utf-8")
            i.modified_at = datetime.now()
            await session.commit()

    return RedirectResponse(f"/chat/group/{id_group}", status_code=302)


@auth()
async def chat_delete(request):
    id = request.path_params["id"]

    async with async_session() as session:
        actor = await get_actor_id(request, session)
        i = await id_and_owner(session, MessageGroup, actor, id)
        if i is None:
            return PlainTextResponse("this is not your message..!", status_code=403)
        if request.method == "GET":
            return templates.TemplateResponse(request, "chat/delete.html", {"i": i})

        await session.delete(i)
        await session.commit()

    return RedirectResponse("/chat/group/list", status_code=302)