import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import anyio
from starlette.exceptions import HTTPException

from db_config.settings import settings


def _send_sync(message: str, to_addr: str) -> None:
    msg = MIMEMultipart()
    msg["From"] = settings.FROM
    msg["To"] = to_addr
    msg["Subject"] = "Subscription"
    msg.attach(MIMEText(message, "plain"))
    context = ssl.create_default_context()
    with smtplib.SMTP(settings.MAIL_SERVER, settings.MAIL_PORT, timeout=30) as server:
        server.starttls(context=context)
        server.login(settings.FROM, settings.MAIL_PASSWORD)
        server.sendmail(msg["From"], [to_addr], msg.as_string())


async def verify_mail(message, verify):
    try:
        await anyio.to_thread.run_sync(_send_sync, str(message), verify)
    except (smtplib.SMTPException, OSError) as exc:
        # вместо голого 500 — понятная ошибка; аккаунт создан, можно /email-verify-resend
        raise HTTPException(
            502, "Не удалось отправить письмо. Повторите отправку позже."
        ) from exc
