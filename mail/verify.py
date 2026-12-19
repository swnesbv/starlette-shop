import anyio

from mail.send import _send_sync


async def verify_mail(message, verify) -> None:
    await anyio.to_thread.run_sync(_send_sync, message, verify)
