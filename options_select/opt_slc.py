import shutil
from pathlib import Path

from sqlalchemy import func, select

from config.settings import BASE_DIR


async def all_total(session, model):
    stmt = await session.execute(select(func.count(model.id)))
    return stmt.scalars().all()


async def for_in(session, model):
    stmt = await session.execute(select(model).order_by(model.id))
    return stmt.scalars().all()


async def for_id(session, model, id):
    stmt = await session.execute(select(model).where(model.id == id))
    return stmt.scalars().first()


async def in_all(session, model):
    stmt = await session.execute(select(model).order_by(model.id))
    return stmt.scalars().all()


async def left_right_first(session, model, left, right):
    stmt = await session.execute(select(model).where(left == right))
    return stmt.scalars().first()


async def left_right_all(session, model, left, right):

    stmt = await session.execute(select(model).where(left == right).order_by(model.id))
    return stmt.scalars().all()


async def id_and_owner(session, model, owner, id):
    stmt = await session.execute(
        select(model).where(model.id == id, model.owner == owner)
    )
    return stmt.scalars().first()


async def owner_request(session, model, owner):
    stmt = await session.execute(
        select(model).where(model.owner == owner).order_by(model.id)
    )
    return stmt.scalars().all()


async def id_fle_delete(request, mdl, id_fle):
    directory = BASE_DIR / f"static/upload/{mdl}/{request.user.email}/{id_fle}"
    if Path(directory).exists():
        shutil.rmtree(directory)
