import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import anyio

from db_config.settings import settings


def _send_sync(message: str, to_addr: str) -> None:
    if not settings.MAIL_PASSWORD:
        print(" mail skipped: MAIL_PASSWORD not set")
        return
    msg = MIMEMultipart()
    msg["From"] = settings.FROM
    msg["To"] = to_addr
    msg["Subject"] = "Subscription"
    msg.attach(MIMEText(str(message), "plain"))
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
        server.starttls()
        server.login(settings.FROM, settings.MAIL_PASSWORD)
        server.sendmail(settings.FROM, [to_addr], msg.as_string())


async def send_mail(message) -> None:
    await anyio.to_thread.run_sync(_send_sync, message, settings.TO_MAIL)