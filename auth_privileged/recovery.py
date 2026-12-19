from datetime import datetime

import bcrypt

from starlette.exceptions import HTTPException
from starlette.responses import Response, RedirectResponse
from starlette.templating import Jinja2Templates

from mail.verify import verify_mail
from account.models import User
from db_config.storage_config import async_session
from options_select.opt_slc import left_right_first

from .token import encode_reset_password, decode_reset_password

templates = Jinja2Templates(directory="templates")


async def reset_password(request):
    if request.method == "POST":
        form = await request.form()
        email = form.get("email")
        async with async_session() as session:
            user = await left_right_first(session, User, User.email, email)
        if not user:
            raise HTTPException(
                401, "Пользователь с таким адресом электронной почты не существует!"
            )
        token = await encode_reset_password(email)
        link = f"{request.base_url}privileged/reset-password-confirm?token={token}"
        await verify_mail(f"Follow the link, reset your password - {link}", email)
        return Response("Ok..! Link to password recovery. Check email")

    return templates.TemplateResponse(request, "auth/reset-password.html")


async def reset_password_verification(request):
    async with async_session() as session:
        email = await decode_reset_password(request)
        user = await left_right_first(session, User, User.email, email)
        if not user:
            raise HTTPException(
                401,
                "Недействительный пользователь..! Пожалуйста, создайте учетную запись",
            )
        form = await request.form()
        password = form.get("password")
        if not password:
            raise HTTPException(400, "Пароль обязателен")
        user.password = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")
        user.modified_at = datetime.now()
        await session.commit()


async def reset_password_confirm(request):
    if request.method == "GET":
        return templates.TemplateResponse(request, "auth/reset-password-confirm.html")
    await reset_password_verification(request)
    return RedirectResponse("/privileged/login", status_code=302)
