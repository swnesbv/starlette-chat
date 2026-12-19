from db_config.settings import settings

from .verify import verify_mail


async def send_mail(message):
    # единая реализация отправки вместо дубликата
    await verify_mail(message, settings.TO_MAIL)