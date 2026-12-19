from sqlalchemy import or_, select

from account.models import User
from .models import PersonCollocutor


async def stop_double(session, obj):
    # исключаем обе стороны: исходящие И входящие диалоги (был только owner)
    stmt = await session.execute(
        select(PersonCollocutor.owner, PersonCollocutor.community).where(
            or_(PersonCollocutor.owner == obj, PersonCollocutor.community == obj)
        )
    )
    excluded = {obj}
    for owner_id, community_id in stmt.all():
        excluded.add(owner_id)
        excluded.add(community_id)
    stmt = await session.execute(
        select(User).where(User.id.not_in(sorted(excluded))).order_by(User.id)
    )
    return stmt.scalars().all()


async def owner_true(session, obj):
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.owner == obj,
            PersonCollocutor.permission.is_(True),
        )
    )
    return stmt.scalars().all()


async def owner_false(session, obj):
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.owner == obj,
            PersonCollocutor.permission.is_(False),
        )
    )
    return stmt.scalars().all()


async def to_user_true(session, obj):
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.community == obj,
            PersonCollocutor.permission.is_(True),
        )
    )
    return stmt.scalars().all()


async def to_user_false(session, obj):
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.community == obj,
            PersonCollocutor.permission.is_(False),
        )
    )
    return stmt.scalars().all()


async def person_collocutor(session, obj, id):
    # принятие приглашения — только адресатом (community)
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.id == id,
            PersonCollocutor.community == obj,
        )
    )
    return stmt.scalars().first()


async def person_collocutor_any(session, obj, id):
    # удаление — любой стороной диалога (owner или community)
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.id == id,
            or_(PersonCollocutor.owner == obj, PersonCollocutor.community == obj),
        )
    )
    return stmt.scalars().first()