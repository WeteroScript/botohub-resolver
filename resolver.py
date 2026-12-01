"""Resolve Botohub Mini App links through its normal browser flow.

No CAPTCHA solving or anti-bot bypass is performed. A result is returned only
when Botohub itself sends a successful redirect in /verify-altcha.
"""

import asyncio
from urllib.parse import urlsplit

from playwright.async_api import Browser
from telethon import TelegramClient
from telethon.tl.functions.messages import RequestAppWebViewRequest
from telethon.tl.types import InputBotAppShortName

from links import START_PARAM, telegram_destination


class VerificationRequired(Exception):
    """The official verification flow did not yield a redirect."""


async def resolve_botohub(
    telegram: TelegramClient,
    browser: Browser,
    start_param: str,
    timeout_seconds: int = 45,
) -> str:
    """Read the authenticated Botohub verification response in Chromium.

    This works without human input *only if* the site's own Turnstile check
    completes automatically. It does not solve or bypass CAPTCHA challenges.
    """
    if not START_PARAM.fullmatch(start_param):
        raise ValueError("Invalid startapp parameter")

    bot = await telegram.get_input_entity("botohub")
    app = InputBotAppShortName(bot_id=bot, short_name="app")
    view = await telegram(
        RequestAppWebViewRequest(
            peer=bot, app=app, platform="web", start_param=start_param
        )
    )

    # Never log this URL: its fragment holds signed Telegram user data.
    context = await browser.new_context()
    page = await context.new_page()
    loop = asyncio.get_running_loop()
    result = loop.create_future()

    async def inspect_response(response):
        try:
            parts = urlsplit(response.url)
            if (
                parts.hostname != "go.botohub.me"
                or parts.path != "/verify-altcha"
                or response.request.method != "POST"
            ):
                return
            data = await response.json()
            if not isinstance(data, dict):
                return
            destination = telegram_destination(data.get("redirect"))
            if destination and not result.done():
                result.set_result(destination)
            elif (data.get("error") or data.get("fallback") or data.get("close")) and not result.done():
                result.set_exception(VerificationRequired("Botohub не подтвердил проверку."))
        except Exception:
            # Navigations can close a page while its response body is read.
            pass

    def on_response(response):
        asyncio.create_task(inspect_response(response))

    page.on("response", on_response)
    try:
        await page.goto(view.url, wait_until="domcontentloaded", timeout=20000)
        try:
            return await asyncio.wait_for(result, timeout=timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise VerificationRequired(
                "Botohub не выдал ссылку автоматически. "
                "Возможно, Cloudflare требует ручной проверки."
            ) from exc
    finally:
        await context.close()
