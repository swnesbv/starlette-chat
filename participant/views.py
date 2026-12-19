from datetime import datetime

from sqlalchemy import select

from starlette.responses import RedirectResponse
from starlette.templating import Jinja2Templates

from account.opt_slc import auth, get_actor_id
from channel.models import GroupChat
from db_config.storage_config import async_session
from options_select.opt_slc import for_id

from .models import PersonParticipant
from .opt_slc import all_true, all_false, stop_double

templates = Jinja2Templates(directory="templates")


async def _owns_group(session, owner_id, group_id):
    if owner_id is None:
        return None
    stmt = await session.execute(
        select(GroupChat).where(GroupChat.id == group_id, GroupChat.owner == owner_id)
    )
    return stmt.scalars().first()


@auth()
async def participant_create(request):
    id = request.path_params["id"]
    async with async_session() as session:
        actor = await get_actor_id(request, session)

        if request.method == "GET":
            double = await stop_double(session, PersonParticipant, actor, id)
            if not double:
                return templates.TemplateResponse(request, "participant/create.html")
            return RedirectResponse(f"/chat/group/{id}", status_code=302)

        form = await request.form()
        double = await stop_double(session, PersonParticipant, actor, id)
        if not double:
            session.add(
                PersonParticipant(
                    owner=actor,
                    community=id,
                    explanatory_note=form.get("explanatory_note", ""),
                    created_at=datetime.now(),
                )
            )
            await session.commit()

    return RedirectResponse(f"/chat/group/{id}", status_code=302)


@auth()
async def participant_list(request):
    id = request.path_params["id"]
    async with async_session() as session:
        actor = await get_actor_id(request, session)
        context = {}
        if await _owns_group(session, actor, id):
            context["in_true"] = await all_true(session, id)
            context["in_false"] = await all_false(session, id)
    return templates.TemplateResponse(request, "participant/list.html", context)


@auth()
async def participant_add(request):
    id = request.path_params["id"]
    async with async_session() as session:
        actor = await get_actor_id(request, session)
        i = await for_id(session, PersonParticipant, id)
        if i is not None and await _owns_group(session, actor, i.community):
            i.permission = True
            i.modified_at = datetime.now()
            await session.commit()
    return RedirectResponse("/chat/group/list", status_code=302)


@auth()
async def participant_delete(request):
    id = request.path_params["id"]
    async with async_session() as session:
        actor = await get_actor_id(request, session)
        i = await for_id(session, PersonParticipant, id)
        if i is not None and await _owns_group(session, actor, i.community):
            await session.delete(i)
            await session.commit()
    return RedirectResponse("/chat/group/list", status_code=302)
