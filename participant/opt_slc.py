from sqlalchemy import select

from participant.models import PersonParticipant


async def person_participant(session, model, obj):
    stmt = await session.execute(select(model).where(model.owner == obj))
    return stmt.scalars().first()


async def all_true(session, id):
    stmt = await session.execute(
        select(PersonParticipant).where(
            PersonParticipant.community == id,
            PersonParticipant.permission.is_(True),
        )
    )
    return stmt.scalars().all()


async def all_false(session, id):
    stmt = await session.execute(
        select(PersonParticipant).where(
            PersonParticipant.community == id,
            PersonParticipant.permission.is_(False),
        )
    )
    return stmt.scalars().all()


async def stop_double(session, model, obj, id):
    stmt = await session.execute(
        select(model).where(model.community == id, model.owner == obj)
    )
    return stmt.scalars().first()
