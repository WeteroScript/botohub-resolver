"""Telegram polling bot for Botohub Mini App link inspection."""

import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message
from dotenv import load_dotenv
from playwright.async_api import async_playwright
from telethon import TelegramClient
from telethon.sessions import StringSession

from links import parse_botohub_link
from resolver import VerificationRequired, resolve_botohub


async def main():
    load_dotenv()
    token = os.environ.get("BOT_TOKEN")
    api_id = os.environ.get("API_ID")
    api_hash = os.environ.get("API_HASH")
    session = os.environ.get("TELETHON_SESSION")
    missing = [
        name for name, value in (
            ("BOT_TOKEN", token),
            ("API_ID", api_id),
            ("API_HASH", api_hash),
            ("TELETHON_SESSION", session),
        )
        if not value
    ]
    if missing:
        raise RuntimeError("Отсутствуют или пусты переменные окружения: " + ", ".join(missing))

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    client = TelegramClient(StringSession(session), int(api_id), api_hash)
    await client.connect()
    if not await client.is_user_authorized():
        await client.disconnect()
        raise RuntimeError("TELETHON_SESSION недействительна. Создайте её через auth.py")

    dispatcher = Dispatcher()
    limiter = asyncio.Semaphore(1)

    @dispatcher.message(CommandStart())
    async def start(message: Message):
        await message.answer(
            "Отправь ссылку вида:\n"
            "https://t.me/botohub/app?startapp=593ndt-UokPDoCXP1cU\n\n"
            "Бот попробует получить конечный адрес автоматически. "
            "При обязательной CAPTCHA сообщит об ограничении."
        )

    @dispatcher.message(F.text)
    async def process(message: Message):
        param = parse_botohub_link(message.text or "")
        if param is None:
            await message.answer("Пришли ссылку https://t.me/botohub/app?startapp=...")
            return
        status = await message.answer("🔎 Проверяю ссылку Botohub...")
        async with limiter:
            try:
                destination = await resolve_botohub(client, browser, param)
                await status.edit_text(f"✅ Конечная ссылка:\n{destination}")
            except VerificationRequired as exc:
                await status.edit_text(f"🔒 {exc}")
            except Exception as exc:
                logging.error("Botohub resolution failed (%s)", type(exc).__name__)
                await status.edit_text("❌ Ошибка проверки. Подробности смотри в журнале бота.")

    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            try:
                async with Bot(token=token) as bot:
                    await dispatcher.start_polling(bot)
            finally:
                await browser.close()
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
