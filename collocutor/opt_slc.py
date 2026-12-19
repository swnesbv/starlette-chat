from sqlalchemy import select

from account.models import User
from .models import PersonCollocutor


async def stop_double(session, obj):

    stmt = await session.execute(
        select(User.id)
        .join(PersonCollocutor, PersonCollocutor.community == User.id)
        .where(PersonCollocutor.owner == obj)
    )
    result = stmt.scalars().all()
    stmt = await session.execute(
        select(User).where(User.id.not_in(result), User.id != obj)
    )
    return stmt.scalars().all()


async def owner_true(session, obj):
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.owner == obj,
            PersonCollocutor.permission.is_(True)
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
    stmt = await session.execute(
        select(PersonCollocutor).where(
            PersonCollocutor.id == id,
            PersonCollocutor.community == obj,
        )
    )
    return stmt.scalars().first()