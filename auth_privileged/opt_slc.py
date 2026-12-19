import functools
import secrets
import string

import jwt

from sqlalchemy import select
from starlette.responses import RedirectResponse

from db_config.settings import settings
from db_config.storage_config import async_session
from account.models import User

from .models import Privileged

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM


async def get_token_privileged(request):
    token = request.cookies.get("privileged")
    if not token:
        return None
    try:
        payload = jwt.decode(token, key, algorithms=[algorithm])
    except jwt.InvalidTokenError:
        return None
    return payload.get("prv_key")


async def get_privileged(request, session):
    prv_key = await get_token_privileged(request)
    if not prv_key:
        return None
    stmt = await session.execute(
        select(Privileged).where(Privileged.prv_key == prv_key)
    )
    return stmt.scalars().first()


async def get_privileged_user(request, session):
    prv = await get_privileged(request, session)
    if not prv or prv.prv_in is None:
        return None
    stmt = await session.execute(
        select(User).where(User.id == prv.prv_in, User.privileged.is_(True))
    )
    return stmt.scalars().first()


async def token_privileged(request, session, model):
    prv = await get_privileged_user(request, session)
    if not prv:
        return []
    stmt = await session.execute(select(model).where(model.owner == prv.id))
    return stmt.scalars().all()


async def get_owner_prv(request, session, model):
    prv = await get_privileged_user(request, session)
    if not prv:
        return []
    stmt = await session.execute(select(model).where(model.owner == prv.id))
    return stmt.scalars().all()


def privileged():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            async with async_session() as session:
                user = await get_privileged_user(request, session)
            if user:
                return await func(request, *a, **ka)
            return RedirectResponse("/privileged/login", status_code=302)

        return wrapper

    return decorator


async def id_and_owner_prv(request, session, model, id):
    prv = await get_privileged_user(request, session)
    if not prv:
        return None
    stmt = await session.execute(
        select(model).where(model.id == id, model.owner == prv.id)
    )
    return stmt.scalars().first()


async def owner_prv(session, model, prv):
    stmt = await session.execute(select(model).where(model.owner == prv.id))
    return stmt.scalars().all()


async def get_random_string():
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(32))
