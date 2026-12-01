"""Telegram polling bot for Botohub Mini App link inspection."""

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message
from dotenv import load_dotenv
from playwright.async_api import async_playwright
from telethon import TelegramClient
from telethon.errors import AuthKeyDuplicatedError
from telethon.sessions import StringSession

from links import parse_botohub_link
from resolver import VerificationRequired, resolve_botohub


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        stream=sys.stdout,
        force=True,
    )
    logging.info("Bot process starting")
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

    logging.info("Required environment variables are present")
    client = TelegramClient(StringSession(session), int(api_id), api_hash)
    logging.info("Connecting Telethon user session")
    try:
        await client.connect()
        authorized = await client.is_user_authorized()
    except AuthKeyDuplicatedError as exc:
        await client.disconnect()
        raise RuntimeError(
            "Telegram аннулировал ключ TELETHON_SESSION из-за повторного использования. "
            "Остановите другие Telethon-процессы и создайте новую сессию через auth.py."
        ) from exc
    if not authorized:
        await client.disconnect()
        raise RuntimeError("TELETHON_SESSION недействительна. Создайте её через auth.py")

    logging.info("Telethon user session authorized")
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
        diagnostics = ["✅ Telethon был авторизован при запуске (ключ мог стать недействительным позже)"]
        async with limiter:
            try:
                destination = await resolve_botohub(
                    client, browser, param, diagnostics=diagnostics
                )
                outcome = f"✅ Конечная ссылка:\n{destination}"
            except VerificationRequired as exc:
                outcome = f"🔒 {exc}"
            except AuthKeyDuplicatedError:
                diagnostics.append("❌ AuthKeyDuplicatedError: Telegram аннулировал ключ сессии")
                outcome = (
                    "🔑 Нужна новая TELETHON_SESSION. Текущий ключ Telegram "
                    "аннулировал из-за повторного использования. "
                    "Останови все процессы с этой сессией, создай новую через auth.py "
                    "и замени её в BotHost. Не публикуй значение сессии."
                )
            except Exception as exc:
                logging.error("Botohub resolution failed (%s)", type(exc).__name__)
                diagnostics.append(f"❌ Сбой: {type(exc).__name__}")
                outcome = "❌ Не удалось завершить проверку Botohub."

        details = "\n".join(diagnostics)
        await status.edit_text(f"{outcome}\n\n📋 Диагностика:\n{details}")

    try:
        logging.info("Starting Playwright")
        async with async_playwright() as playwright:
            logging.info("Launching Chromium")
            browser = await playwright.chromium.launch(headless=True)
            logging.info("Chromium launched")
            try:
                async with Bot(token=token) as bot:
                    me = await bot.get_me()
                    logging.info("Telegram bot authorized: @%s", me.username)
                    # Polling cannot receive updates while a webhook is active.
                    await bot.delete_webhook(drop_pending_updates=False)
                    logging.info("Webhook cleared; starting long polling")
                    await dispatcher.start_polling(bot)
            finally:
                await browser.close()
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
