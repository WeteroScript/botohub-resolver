"""Create a Telegram *user* session locally; do not run on a public console."""

import asyncio
import os

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.sessions import StringSession


async def main():
    load_dotenv()
    api_id = os.getenv("API_ID")
    api_hash = os.getenv("API_HASH")
    if not api_id or not api_hash:
        raise RuntimeError("Добавь API_ID и API_HASH в .env")
    async with TelegramClient(StringSession(), int(api_id), api_hash) as client:
        print("\nСЕКРЕТ: не публикуй эту строку в GitHub или в чатах.")
        print("TELETHON_SESSION=" + client.session.save())


if __name__ == "__main__":
    asyncio.run(main())
