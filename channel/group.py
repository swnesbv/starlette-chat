from datetime import datetime

from sqlalchemy import select

from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.templating import Jinja2Templates

from account.opt_slc import auth, get_actor_id
from db_config.storage_config import async_session
from options_select.opt_slc import for_in, left_right_all, for_id, id_and_owner
from auth_privileged.opt_slc import get_privileged_user
from participant.models import PersonParticipant

from .models import MessageGroup, GroupChat
from .opt_slc import in_obj_participant, in_obj_accepted, group_fernet, decrypt_message

templates = Jinja2Templates(directory="templates")


@auth()
async def group_create(request):
    async with async_session() as session:
        if request.method == "GET":
            return templates.TemplateResponse(request, "group/create.html")

        actor = await get_actor_id(request, session)
        if actor is None:
            return RedirectResponse("/account/login", status_code=302)
        stmt = await session.execute(select(GroupChat.owner).limit(0))
        user_row = await for_id(
            session, __import__("account.models", fromlist=["User"]).User, actor
        )
        owner_email = user_row.email

        form = await request.form()
        title = form.get("title")
        description = form.get("description", "")
        if not title:
            raise HTTPException(400, "title обязателен")

        new = GroupChat(
            title=title,
            description=description,
            owner=actor,
            created_at=datetime.now(),
        )
        session.add(new)
        await session.flush()

        f = group_fernet(new.id)
        session.add(
            PersonParticipant(
                permission=True,
                owner=actor,
                community=new.id,
                created_at=datetime.now(),
            )
        )
        first_message = f.encrypt(
            f"New message admin group-{owner_email}..!".encode("utf-8")
        ).decode("utf-8")
        session.add(
            MessageGroup(
                owner=actor,
                id_group=new.id,
                message=first_message,
                created_at=datetime.now()
            )
        )
        await session.commit()

    return RedirectResponse(f"/chat/group/{new.id}", status_code=302)


@auth()
async def group_update(request):
    id = request.path_params["id"]
    async with async_session() as session:
        actor = await get_actor_id(request, session)
        detail = await id_and_owner(session, GroupChat, actor, id)
        if detail is None:
            return PlainTextResponse(
                "You are banned - this is not your group..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(
                request, "group/update.html", {"detail": detail}
            )

        form = await request.form()
        detail.title = form.get("title") or detail.title
        detail.description = form.get("description", detail.description)
        detail.modified_at = datetime.now()
        await session.commit()

    return RedirectResponse(f"/chat/group/{detail.id}", status_code=302)


@auth()
async def group_delete(request):
    id = request.path_params["id"]
    async with async_session() as session:
        actor = await get_actor_id(request, session)
        i = await id_and_owner(session, GroupChat, actor, id)
        if i is None:
            return PlainTextResponse("this is not your group..!", status_code=403)
        if request.method == "GET":
            return templates.TemplateResponse(request, "group/delete.html", {"i": i})

        await session.delete(i)
        await session.commit()

    return RedirectResponse("/chat/group/list", status_code=302)


@auth()
async def group_details(request):
    id = request.path_params["id"]
    async with async_session() as session:
        gh = await for_id(session, GroupChat, id)
        if gh is None:
            raise HTTPException(404, "Группа не найдена")
        prv = await get_privileged_user(request, session)
        result = await left_right_all(session, MessageGroup, MessageGroup.id_group, id)

        f = group_fernet(id)
        group_chat = [
            {
                "id": i.id,
                "message": decrypt_message(f, i.message),
                "file": i.file,
                "created_at": i.created_at,
                "modified_at": i.modified_at,
                "owner": i.owner,
                "id_group": i.id_group,
            }
            for i in result
        ]

        context = {
            "i": gh,
            "prv": prv,
            "id_group": id,
            "group_chat": group_chat,
        }
        if prv:
            context["for_prv"] = await in_obj_participant(session, prv.id, id)
            context["for_prv_accepted"] = await in_obj_accepted(session, prv.id, id)
        user_id = getattr(request.user, "user_id", None)
        if user_id:
            context["for_user"] = await in_obj_participant(session, user_id, id)
            context["for_user_accepted"] = await in_obj_accepted(session, user_id, id)

    return templates.TemplateResponse(request, "group/details.html", context)


async def group_list(request):
    async with async_session() as session:
        result = await for_in(session, GroupChat)
    return templates.TemplateResponse(request, "group/list.html", {"result": result})
