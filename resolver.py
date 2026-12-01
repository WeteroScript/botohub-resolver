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
    diagnostics: list[str] | None = None,
) -> str:
    """Read the normal verification response; report safe diagnostics.

    Botohub's signed WebView URL, CAPTCHA tokens and response bodies are never
    included in diagnostics. No CAPTCHA solving or bypass is attempted.
    """
    def record(line: str):
        if diagnostics is not None and len(diagnostics) < 30:
            diagnostics.append(line)

    if not START_PARAM.fullmatch(start_param):
        raise ValueError("Invalid startapp parameter")

    record("🔑 Получаю Mini App через Telethon…")
    bot = await telegram.get_input_entity("botohub")
    record("✅ Бот @botohub найден")
    app = InputBotAppShortName(bot_id=bot, short_name="app")
    view = await telegram(
        RequestAppWebViewRequest(
            peer=bot, app=app, platform="web", start_param=start_param
        )
    )
    record("✅ Telegram выдал авторизованный URL Mini App")

    # view.url contains signed Telegram user data: never log or send it.
    context = await browser.new_context()
    page = await context.new_page()
    loop = asyncio.get_running_loop()
    result = loop.create_future()
    seen_request = False
    seen_page_error = False

    def is_verify_request(request) -> bool:
        parts = urlsplit(request.url)
        return (
            parts.hostname == "go.botohub.me"
            and parts.path == "/verify-altcha"
            and request.method == "POST"
        )

    def on_request(request):
        nonlocal seen_request
        if is_verify_request(request) and not seen_request:
            seen_request = True
            record("📤 POST /verify-altcha отправлен")

    def on_page_error(_error):
        nonlocal seen_page_error
        if not seen_page_error:
            seen_page_error = True
            record("⚠️ В браузере произошла ошибка JavaScript (текст скрыт)")

    async def inspect_response(response):
        if not is_verify_request(response.request):
            return
        try:
            data = await response.json()
            if not isinstance(data, dict):
                record("⚠️ /verify-altcha: ответ не является JSON-объектом")
                return

            destination = telegram_destination(data.get("redirect"))
            if destination:
                record("✅ Получен действительный Telegram redirect")
                if not result.done():
                    result.set_result(destination)
            elif data.get("redirect"):
                record("⚠️ Получен redirect, но это не Telegram-ссылка")
            elif data.get("error") or data.get("fallback") or data.get("close"):
                record("⛔ Сервер отклонил проверку или предложил резервный переход")
                if not result.done():
                    result.set_exception(
                        VerificationRequired("Botohub не подтвердил проверку.")
                    )
            else:
                record("ℹ️ /verify-altcha: поле redirect отсутствует")
        except Exception:
            record("⚠️ Не удалось прочитать ответ /verify-altcha")

    def on_response(response):
        if is_verify_request(response.request):
            record(f"📥 /verify-altcha: HTTP {response.status}")
            asyncio.create_task(inspect_response(response))

    page.on("request", on_request)
    page.on("response", on_response)
    page.on("pageerror", on_page_error)
    try:
        record("🌐 Открываю страницу Botohub в Chromium…")
        response = await page.goto(
            view.url, wait_until="domcontentloaded", timeout=20000
        )
        if response is not None:
            record(f"🌐 Страница Botohub: HTTP {response.status}")
        else:
            record("🌐 Страница открыта без HTTP-ответа")

        challenge_count = await page.locator(
            '.cf-turnstile, iframe[src*="challenges.cloudflare.com"]'
        ).count()
        record(
            "🧩 Cloudflare Turnstile обнаружен"
            if challenge_count
            else "ℹ️ Элемент Turnstile не обнаружен"
        )

        try:
            return await asyncio.wait_for(result, timeout=timeout_seconds)
        except asyncio.TimeoutError as exc:
            if not seen_request:
                try:
                    state = await page.evaluate("""() => ({
                        telegramData: !!new URLSearchParams(
                            location.hash.slice(1)
                        ).get('tgWebAppData'),
                        handlerReady: typeof window.__trySubmit === 'function',
                        turnstilePassed: !!window.__tsToken,
                        errorVisible: (() => {
                            const e = document.getElementById('error');
                            return !!e && getComputedStyle(e).display !== 'none';
                        })()
                    })""")
                    record(
                        "🔐 Данные Telegram Mini App присутствуют"
                        if state["telegramData"]
                        else "⚠️ Данные Telegram Mini App в URL отсутствуют"
                    )
                    record(
                        "✅ Обработчик Botohub готов"
                        if state["handlerReady"]
                        else "⚠️ Обработчик Botohub не инициализировался"
                    )
                    record(
                        "✅ Turnstile выдал токен браузеру"
                        if state["turnstilePassed"]
                        else "❌ Turnstile не выдал токен браузеру"
                    )
                    if state["errorVisible"]:
                        record("⚠️ На странице показано сообщение об ошибке")
                except Exception:
                    record("⚠️ Не удалось прочитать состояние браузера")
            record(
                "⏳ Запрос /verify-altcha не отправлялся"
                if not seen_request
                else "⏳ Запрос был отправлен, но успешный redirect не получен"
            )
            raise VerificationRequired(
                "Botohub не выдал конечную ссылку за время ожидания. "
                "Причину смотри в диагностике ниже."
            ) from exc
    finally:
        await context.close()
