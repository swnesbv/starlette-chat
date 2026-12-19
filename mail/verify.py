import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import anyio

from db_config.settings import settings


def _send_sync(message: str, to_addr: str) -> None:
    msg = MIMEMultipart()
    msg["From"] = settings.FROM
    msg["To"] = to_addr
    msg["Subject"] = "Subscription"
    msg.attach(MIMEText(message, "plain"))
    with smtplib.SMTP(settings.MAIL_SERVER, settings.MAIL_PORT, timeout=30) as server:
        server.starttls()
        server.login(settings.FROM, settings.MAIL_PASSWORD)
        server.sendmail(msg["From"], [to_addr], msg.as_string())


async def verify_mail(message, verify):
    await anyio.to_thread.run_sync(_send_sync, str(message), verify)
