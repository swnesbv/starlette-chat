from datetime import datetime, timedelta, timezone
from pathlib import Path

import bcrypt
import jwt
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse, PlainTextResponse
from starlette.status import HTTP_400_BAD_REQUEST
from starlette.templating import Jinja2Templates

from img import img
from account.models import User
from mail.verify import verify_mail
from db_config.settings import settings
from db_config.storage_config import async_session
from options_select.opt_slc import left_right_first

from .token import mail_verify
from .models import Privileged
from .opt_slc import (
    get_random_string,
    privileged,
    get_token_privileged,
    get_privileged_user,
)

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM

templates = Jinja2Templates(directory="templates")


async def prv_login(request):
    if request.method == "GET":
        return templates.TemplateResponse(request, "auth/login.html")

    form = await request.form()
    email = form.get("email")
    password = form.get("password")
    if not (email and password):
        raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid login")

    async with async_session() as session:
        stmt = await session.execute(select(User).where(User.email == email))
        user = stmt.scalars().first()
        # пароль ПЕРВЫМ, единая ошибка — без перечисления email
        if not user or not bcrypt.checkpw(
            password.encode("utf-8"), user.password.encode("utf-8")
        ):
            raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid login")
        if not user.privileged:
            return RedirectResponse("/account/login", status_code=302)
        if not user.email_verified or not user.is_active:
            raise HTTPException(
                401,
                "Электронная почта не подтверждена. Проверьте свою почту, "
                "чтобы узнать, как пройти верификацию.",
            )

        user.last_login_date = datetime.now()
        await session.execute(delete(Privileged).where(Privileged.prv_in == user.id))
        prv_key = await get_random_string()
        session.add(Privileged(prv_key=prv_key, prv_in=user.id))
        await session.commit()

    now = datetime.now(timezone.utc)
    payload = {
        "prv_key": prv_key,
        "iat": now,
        "exp": now + timedelta(days=settings.SESSION_EXPIRY_DAYS),
    }
    token = jwt.encode(payload, key, algorithm)
    response = RedirectResponse("/", status_code=302)
    response.set_cookie(
        "privileged",
        token,
        path="/",
        httponly=True,
        samesite="lax",
        secure=not settings.DEBUG,
        max_age=settings.SESSION_EXPIRY_DAYS * 86400,
    )
    return response


@privileged()
async def prv_logout(request):
    if request.method == "GET":
        return templates.TemplateResponse(request, "auth/logout.html")

    prv_key = await get_token_privileged(request)
    if prv_key:
        async with async_session() as session:
            await session.execute(
                delete(Privileged).where(Privileged.prv_key == prv_key)
            )
            await session.commit()
    response = RedirectResponse("/", status_code=302)
    response.delete_cookie("privileged", path="/")
    return response


@privileged()
async def prv_update(request):
    basewidth = 256
    id = request.path_params["id"]

    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
        prv = await get_privileged_user(request, session)
        if i is None:
            raise HTTPException(404, "Пользователь не найден")
        # guard: cookie мог истечь между декоратором и вьюхой
        if prv is None or prv.id != i.id:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )

        if request.method == "GET":
            return templates.TemplateResponse(
                request, "auth/update.html", {"i": i, "prv": prv}
            )

        form = await request.form()
        name = form.get("name") or i.name
        file = form.get("file")
        del_obj = form.get("del_bool")
        has_file = isinstance(file, UploadFile) and file.filename

        if name != i.name and await left_right_first(session, User, User.name, name):
            raise HTTPException(HTTP_400_BAD_REQUEST, "name already registered..!")

        i.name = name
        i.modified_at = datetime.now()
        if has_file:
            i.file = await img.user_img_creat(file, i.email, basewidth)
        elif del_obj:
            if i.file and Path(f".{i.file}").exists():
                Path(f".{i.file}").unlink()
            i.file = None
        try:
            await session.commit()
        except IntegrityError as exc:
            raise HTTPException(HTTP_400_BAD_REQUEST, "name уже занят") from exc

    return RedirectResponse(f"/privileged/details/{id}", status_code=302)


@privileged()
async def prv_delete(request):
    id = request.path_params["id"]

    async with async_session() as session:
        prv = await get_privileged_user(request, session)
        if prv is None or prv.id != id:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, "auth/delete.html")

        i = await left_right_first(session, User, User.id, id)
        if i is None:
            raise HTTPException(404, "Пользователь не найден")
        await session.execute(delete(Privileged).where(Privileged.prv_in == id))
        await img.del_user(i.email)
        await session.delete(i)
        await session.commit()

    response = RedirectResponse("/", status_code=302)
    response.delete_cookie("privileged", path="/")
    return response


async def verify_email(request):
    return await mail_verify(request)


async def resend_email(request):
    if request.method == "POST":
        form = await request.form()
        email = form.get("email")
        async with async_session() as session:
            user = await left_right_first(session, User, User.email, email)
            if not user:
                raise HTTPException(
                    401, "Пользователь с таким адресом электронной почты не существует!"
                )
            if user.email_verified:
                raise HTTPException(400, "Электронная почта уже проверена!")

        now = datetime.now(timezone.utc)
        payload = {
            "email": email,
            "exp": now + timedelta(minutes=settings.EMAIL_TOKEN_EXPIRY_MINUTES),
            "iat": now,
            "scope": "email_verification",
        }
        token = jwt.encode(payload, key, algorithm)
        link = f"{request.base_url}privileged/email-verify?token={token}"
        await verify_mail(f"Follow the link, confirm your email - {link}", email)
        return RedirectResponse(
            "/messages?msg=Go to the specified email address..", status_code=302
        )

    return templates.TemplateResponse(request, "auth/resend.html")


@privileged()
async def prv_list(request):
    async with async_session() as session:
        # ИСПРАВЛЕНО: без selectinload шаблон auth/list.html ловил MissingGreenlet
        stmt = await session.execute(
            select(User).options(
                selectinload(User.user_group),
                selectinload(User.user_chat),
                selectinload(User.one_chat),
                selectinload(User.user_one_one),
                selectinload(User.user_participant),
            )
        )
        result = stmt.scalars().all()
    return templates.TemplateResponse(request, "auth/list.html", {"result": result})


@privileged()
async def prv_detail(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
        prv = await get_privileged_user(request, session)
    if i is None:
        return RedirectResponse("/privileged/list", status_code=302)
    return templates.TemplateResponse(
        request, "auth/details.html", {"i": i, "prv": prv}
    )