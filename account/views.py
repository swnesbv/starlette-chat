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
from auth_privileged.models import Privileged
from mail.verify import verify_mail
from db_config.settings import settings
from db_config.storage_config import async_session
from options_select.opt_slc import left_right_first
from auth_privileged.opt_slc import get_privileged_user

from .token import mail_verify
from .opt_slc import visited, on_off_visited

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM

templates = Jinja2Templates(directory="templates")


def _email_token(email):
    now = datetime.now(timezone.utc)
    payload = {
        "email": email,
        "exp": now + timedelta(minutes=settings.EMAIL_TOKEN_EXPIRY_MINUTES),
        "iat": now,
        "scope": "email_verification",
    }
    return jwt.encode(payload, key, algorithm)


async def user_register(request):
    if request.method == "POST":
        form = await request.form()
        name = form.get("name")
        email = form.get("email")
        password = form.get("password")
        if not (name and email and password):
            raise HTTPException(
                HTTP_400_BAD_REQUEST, "name, email, password обязательны"
            )
        # минимальная валидация: email также используется в путях загрузки файлов
        if "@" not in email or "/" in email or "\\" in email or len(email) > 120:
            raise HTTPException(HTTP_400_BAD_REQUEST, "Некорректный email")

        async with async_session() as session:
            if await left_right_first(session, User, User.name, name):
                raise HTTPException(HTTP_400_BAD_REQUEST, "name already registered..!")
            if await left_right_first(session, User, User.email, email):
                raise HTTPException(HTTP_400_BAD_REQUEST, "email already registered..!")

            password_hash = bcrypt.hashpw(
                password.encode("utf-8"), bcrypt.gensalt()
            ).decode("utf-8")
            session.add(
                User(
                    name=name,
                    email=email,
                    password=password_hash,
                    created_at=datetime.now(),
                )
            )
            try:
                await session.commit()
            except IntegrityError as exc:
                raise HTTPException(
                    HTTP_400_BAD_REQUEST, "name или email уже зарегистрированы"
                ) from exc

        token = _email_token(email)
        link = f"{request.base_url}account/email-verify?token={token}"
        await verify_mail(f"Follow the link, confirm your email - {link}", email)
        return RedirectResponse(
            "/messages?msg=Go to the specified email address..", status_code=302
        )

    return templates.TemplateResponse(request, "auth/register.html")


async def user_login(request):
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
        # пароль проверяем ПЕРВЫМ; единая ошибка — без перечисления email
        if not user or not bcrypt.checkpw(
            password.encode("utf-8"), user.password.encode("utf-8")
        ):
            raise HTTPException(HTTP_400_BAD_REQUEST, "Invalid login")
        if user.privileged:
            return RedirectResponse("/privileged/login", status_code=302)
        if not user.email_verified or not user.is_active:
            raise HTTPException(
                401,
                "Электронная почта не подтверждена. Проверьте свою почту, "
                "чтобы узнать, как пройти верификацию.",
            )

        user.last_login_date = datetime.now()
        await session.commit()

    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "iat": now,
        "exp": now + timedelta(days=settings.SESSION_EXPIRY_DAYS),
    }
    token = jwt.encode(payload, key, algorithm)
    response = RedirectResponse("/", status_code=302)
    response.set_cookie(
        "visited",
        token,
        path="/",
        httponly=True,
        samesite="lax",
        secure=not settings.DEBUG,
        max_age=settings.SESSION_EXPIRY_DAYS * 86400,
    )
    return response


@visited()
async def user_update(request):
    basewidth = 256
    id = request.path_params["id"]

    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
        if i is None:
            raise HTTPException(404, "Пользователь не найден")
        if request.user.user_id != i.id:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )

        if request.method == "GET":
            return templates.TemplateResponse(request, "auth/update.html", {"i": i})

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

    return RedirectResponse(f"/account/details/{id}", status_code=302)


@visited()
async def user_delete(request):
    id = request.path_params["id"]

    async with async_session() as session:
        if request.user.user_id != id:
            return PlainTextResponse(
                "You are banned - this is not your account..!", status_code=403
            )
        if request.method == "GET":
            return templates.TemplateResponse(request, "auth/delete.html")

        i = await left_right_first(session, User, User.id, id)
        if i is None:
            raise HTTPException(404, "Пользователь не найден")
        # чистим privileged-записи (на старых БД без FK это единственный механизм)
        await session.execute(delete(Privileged).where(Privileged.prv_in == id))
        await img.del_user(i.email)
        await session.delete(i)
        await session.commit()

    response = RedirectResponse("/", status_code=302)
    response.delete_cookie("visited", path="/")
    return response


@on_off_visited()
async def user_logout(request):
    if request.method == "GET":
        return templates.TemplateResponse(request, "auth/logout.html")
    response = RedirectResponse("/", status_code=302)
    response.delete_cookie("visited", path="/")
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

        token = _email_token(email)
        link = f"{request.base_url}account/email-verify?token={token}"
        await verify_mail(f"Follow the link, confirm your email - {link}", email)
        return RedirectResponse(
            "/messages?msg=Go to the specified email address..", status_code=302
        )

    return templates.TemplateResponse(request, "auth/resend.html")


async def user_list(request):
    async with async_session() as session:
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


async def user_detail(request):
    id = request.path_params["id"]
    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
        prv = await get_privileged_user(request, session)
    if i is None:
        return RedirectResponse("/account/list", status_code=302)
    return templates.TemplateResponse(
        request, "auth/details.html", {"i": i, "prv": prv}
    )
