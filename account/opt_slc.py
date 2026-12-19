import functools

import jwt

from starlette.responses import RedirectResponse

from db_config.settings import settings
from db_config.storage_config import async_session
from options_select.opt_slc import left_right_first
from auth_privileged.opt_slc import get_privileged_user

from .models import User

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM


async def get_token_visited(request):
    token = request.cookies.get("visited")
    if not token:
        return None
    try:
        payload = jwt.decode(token, key, algorithms=[algorithm])
    except jwt.InvalidTokenError:
        return None
    return payload.get("email")


async def vst_user(request, session):
    email = await get_token_visited(request)
    if not email:
        return None
    return await left_right_first(session, User, User.email, email)


async def get_actor_id(request, session):
    prv = await get_privileged_user(request, session)
    if prv:
        return prv.id
    return getattr(request.user, "user_id", None)


def on_off_visited():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            if await get_token_visited(request):
                return await func(request, *a, **ka)
            return RedirectResponse("/account/login", status_code=302)

        return wrapper

    return decorator


def visited():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            async with async_session() as session:
                user = await vst_user(request, session)
            if user:
                return await func(request, *a, **ka)
            return RedirectResponse("/account/login", status_code=302)

        return wrapper

    return decorator


def auth():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            async with async_session() as session:
                user = await vst_user(request, session)
                if not user:
                    user = await get_privileged_user(request, session)
            if user:
                return await func(request, *a, **ka)
            return RedirectResponse("/account/login", status_code=302)

        return wrapper

    return decorator


async def get_token_vst(request):
    return request.cookies.get("visited") or None


async def get_payload_vst(request):
    return await get_token_vst(request)


async def get_vst(request):
    token = await get_payload_vst(request)
    if not token:
        return None
    try:
        payload = jwt.decode(token, key, algorithms=[algorithm])
    except jwt.InvalidTokenError:
        return None
    return payload.get("email")


async def auth_token(request, i):
    return request.cookies.get(i) or None


async def get_auth(request, i):
    return await auth_token(request, i)
