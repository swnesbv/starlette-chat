from datetime import datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError

from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse
from starlette.templating import Jinja2Templates

from account.models import User
from account.opt_slc import auth, get_actor_id
from db_config.storage_config import async_session
from options_select.opt_slc import for_id
from channel.models import OneOneChat
from auth_privileged.opt_slc import get_random_string, get_privileged_user

from .models import PersonCollocutor
from .opt_slc import (
    stop_double,
    owner_true,
    owner_false,
    to_user_true,
    to_user_false,
    person_collocutor,
    person_collocutor_any,
)

templates = Jinja2Templates(directory="templates")


@auth()
async def collocutor_create(request):
    async with async_session() as session:
        actor = await get_actor_id(request, session)

        if request.method == "GET":
            obj_list = await stop_double(session, actor)
            return templates.TemplateResponse(
                request, "collocutor/create.html", {"obj_list": obj_list}
            )

        form = await request.form()
        try:
            community = int(form.get("community"))
        except (TypeError, ValueError):
            raise HTTPException(400, "community обязателен")
        if community == actor:
            raise HTTPException(400, "Нельзя создать диалог с самим собой")
        # ИСПРАВЛЕНО: проверка существования адресата (иначе FK -> 500)
        if await for_id(session, User, community) is None:
            raise HTTPException(400, "Пользователь не найден")

        exists = await session.execute(
            select(PersonCollocutor).where(
                or_(
                    and_(
                        PersonCollocutor.owner == actor,
                        PersonCollocutor.community == community,
                    ),
                    and_(
                        PersonCollocutor.owner == community,
                        PersonCollocutor.community == actor,
                    ),
                )
            )
        )
        if exists.scalars().first():
            return RedirectResponse("/collocutor/owner-list", status_code=302)

        session.add(
            PersonCollocutor(
                owner=actor,
                community=community,
                explanatory_note=form.get("explanatory_note", ""),
                created_at=datetime.now(),
            )
        )
        try:
            await session.commit()
        except IntegrityError as exc:
            raise HTTPException(400, "Диалог уже существует") from exc

    return RedirectResponse("/collocutor/owner-list", status_code=302)


@auth()
async def collocutor_add(request):
    id = request.path_params["id"]
    async with async_session() as session:
        actor = await get_actor_id(request, session)
        i = await person_collocutor(session, actor, id)
        if i is None:
            return RedirectResponse("/collocutor/to-user-list", status_code=302)

        # ИСПРАВЛЕНО: идемпотентность — повторный вызов не сбрасывает ref_num
        if i.permission and i.ref_num:
            return RedirectResponse(f"/chat/user/{i.ref_num}", status_code=302)

        i.permission = True
        i.ref_num = await get_random_string()
        i.modified_at = datetime.now()
        session.add(
            OneOneChat(
                owner=actor,
                one_one=i.id,
                message="message",
                created_at=datetime.now(),
            )
        )
        await session.commit()
        ref_num = i.ref_num

    return RedirectResponse(f"/chat/user/{ref_num}", status_code=302)


@auth()
async def collocutor_delete(request):
    id = request.path_params["id"]
    async with async_session() as session:
        actor = await get_actor_id(request, session)
        # ИСПРАВЛЕНО: удалить может и инициатор (owner), и адресат (community)
        i = await person_collocutor_any(session, actor, id)
        if i is not None:
            await session.delete(i)
            await session.commit()
    return RedirectResponse("/collocutor/owner-list", status_code=302)


@auth()
async def call_owner(request):
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        actor = await get_actor_id(request, session)
        i_true = await owner_true(session, actor)
        i_false = await owner_false(session, actor)
    return templates.TemplateResponse(
        request,
        "collocutor/list.html",
        {"prv": prv, "i_true": i_true, "i_false": i_false},
    )


@auth()
async def call_to_user(request):
    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        actor = await get_actor_id(request, session)
        i_true = await to_user_true(session, actor)
        i_false = await to_user_false(session, actor)
    return templates.TemplateResponse(
        request,
        "collocutor/list.html",
        {"prv": prv, "i_true": i_true, "i_false": i_false},
    )
