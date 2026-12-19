from datetime import datetime, timedelta, timezone

import jwt

from starlette.exceptions import HTTPException
from starlette.responses import RedirectResponse

from account.models import User
from db_config.storage_config import async_session
from db_config.settings import settings
from options_select.opt_slc import left_right_first

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM


async def verify_decode(request):
    token = request.query_params.get("token")
    if not token:
        raise HTTPException(401, "Token missing")
    try:
        payload = jwt.decode(token, key, algorithms=[algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(401, "Email token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, "Invalid email token") from exc

    if payload.get("scope") != "email_verification":
        raise HTTPException(401, "Invalid scope for token")
    email = payload.get("email")
    if not email:
        raise HTTPException(401, "Invalid email token")
    return email


async def mail_verify(request):
    async with async_session() as session:
        email = await verify_decode(request)
        user = await left_right_first(session, User, User.email, email)
        if not user:
            raise HTTPException(
                401,
                "Недействительный пользователь..! Пожалуйста, создайте учетную запись",
            )
        if user.email_verified:
            raise HTTPException(400, "Электронная почта пользователя уже подтверждена!")

        user.email_verified = True
        user.is_active = True
        await session.commit()
    return RedirectResponse("/", status_code=302)


async def encode_reset_password(email):
    now = datetime.now(timezone.utc)
    payload = {
        "email": email,
        "exp": now + timedelta(minutes=settings.EMAIL_TOKEN_EXPIRY_MINUTES),
        "iat": now,
        "scope": "reset_password",
    }
    return jwt.encode(payload, key, algorithm)


async def decode_reset_password(request):
    token = request.query_params.get("token")
    if not token:
        raise HTTPException(401, "Token missing")
    try:
        payload = jwt.decode(token, key, algorithms=[algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(401, "Email token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, "Invalid email token") from exc

    if payload.get("scope") != "reset_password":
        raise HTTPException(401, "Invalid scope for token")
    email = payload.get("email")
    if not email:
        raise HTTPException(401, "Invalid email token")
    return email