# Botohub Resolver — Telegram-бот

Python-бот для проверки Mini App-ссылок вида `https://t.me/botohub/app?startapp=...`.

**Ограничение:** программа **не обходит и не решает CAPTCHA**. Она запускает оригинальный Mini App в Chromium, получает авторизованный URL через пользовательскую сессию Telethon и считывает `redirect` только из успешного ответа `/verify-altcha`. Если Cloudflare Turnstile требует участия человека или Botohub отклоняет проверку, конечная ссылка **не будет получена**. На конкретной защищённой ссылке автоматический успех не подтверждён.

## Требования

- Linux-хостинг с Python 3.11+ и Chromium, устанавливаемым через Playwright
- Токен Telegram-бота от [@BotFather](https://t.me/BotFather)
- `API_ID`, `API_HASH` пользовательского приложения с [my.telegram.org](https://my.telegram.org/)
- Авторизованная **пользовательская** сессия Telethon (`TELETHON_SESSION`)

Bot API-токен не заменяет пользовательскую сессию: `messages.requestAppWebView` вызывается через пользовательский Telegram API.

## Запуск на BotHost с собственным Dockerfile

В корне репозитория уже есть `Dockerfile`, использующий официальный образ Playwright с Chromium.
Он автоматически устанавливает зависимости и задаёт команду запуска `python -u bot.py`.
**Не нужно** отдельно устанавливать Chromium в командной строке BotHost.

В настройках BotHost:

1. Источник: `WeteroScript/botohub-resolver`, ветка `main`.
2. Включите **«Использовать собственный Dockerfile»**.
3. Установите секретные переменные окружения, перечисленные ниже.
4. Выполните **«Обновить из Git» / новый деплой**, а не только перезапуск.
5. Откройте **«Логи работы»**, не «Логи сборки»: ожидаются сообщения `Bot process starting`, `Telethon user session authorized`, `Chromium launched`, `Webhook cleared; starting long polling`.

Если **«Логи работы» пустые**, проверьте статус контейнера, выбранную ветку и используемый коммит. Успешная сборка сама по себе не означает, что запущен процесс бота.

### Запуск без собственного Dockerfile на Linux

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
python bot.py
```

1. Скопируйте `.env.example` в `.env` **локально** (или используйте секретные переменные окружения BotHost).
2. Заполните `API_ID` и `API_HASH`.
3. На **доверенном устройстве** выполните `python auth.py`, введите номер телефона, код Telegram и, при необходимости, облачный пароль. Скрипт выведет `TELETHON_SESSION`; это полноценный секрет доступа к аккаунту.
4. Установите `BOT_TOKEN` и `TELETHON_SESSION` в **приватные переменные окружения** на BotHost. Не публикуйте их в GitHub, логах или чатах.
5. Контейнер запускает `python bot.py` через Dockerfile автоматически.

Напишите вашему боту `/start` и отправьте ссылку Botohub. При успешной проверке он вернёт конечную ссылку, иначе сообщит о необходимости проверки.

## Проверка

```bash
python -m unittest discover -s tests -v
python -m compileall -q bot.py auth.py resolver.py links.py
```

Тесты проверяют обработку ссылок, но **не** подтверждают успешное прохождение Turnstile в реальном браузере. Для реальной проверки требуются учётные данные, Chromium и запуск на хостинге.

## Безопасность

Никогда не отправляйте подписанные URL `tgWebAppData`, файл сессии, `TELETHON_SESSION`, `API_HASH` или `BOT_TOKEN` в публичный репозиторий. Приложение не сохраняет эти данные в GitHub. Пользовательская сессия должна принадлежать аккаунту, которым вы вправе управлять.
