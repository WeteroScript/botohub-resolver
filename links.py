"""Pure URL validation helpers (no network requests)."""

import re
from urllib.parse import parse_qs, urlsplit


START_PARAM = re.compile(r"^[A-Za-z0-9_-]{1,512}$")
LINK = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
TELEGRAM_HOSTS = {"t.me", "telegram.me", "telegram.dog"}


def parse_botohub_link(text: str) -> str | None:
    """Accept only the Botohub /app startapp link, not an arbitrary URL."""
    for match in LINK.finditer(text):
        url = match.group(0).rstrip(".,);]")
        try:
            parts = urlsplit(url)
            if (
                parts.scheme.lower() != "https"
                or parts.hostname not in TELEGRAM_HOSTS
                or parts.username is not None
                or parts.password is not None
                or parts.port is not None
                or parts.path.rstrip("/").lower() != "/botohub/app"
            ):
                continue
            values = parse_qs(parts.query).get("startapp", [])
            if len(values) == 1 and START_PARAM.fullmatch(values[0]):
                return values[0]
        except ValueError:
            continue
    return None


def telegram_destination(raw: object) -> str | None:
    """Validate the real redirect. Do not treat a fallback as a result."""
    if not isinstance(raw, str):
        return None
    try:
        parsed = urlsplit(raw)
        if parsed.scheme.lower() in {"https", "http"}:
            if parsed.hostname not in TELEGRAM_HOSTS:
                return None
            if parsed.username or parsed.password or parsed.port:
                return None
            if not parsed.path.strip("/"):
                return None
            return raw
        if parsed.scheme.lower() == "tg":
            if parsed.netloc == "resolve":
                domain = parse_qs(parsed.query).get("domain", [""])[0]
                if re.fullmatch(r"[A-Za-z0-9_]{5,32}", domain):
                    return raw
            if parsed.netloc == "join":
                invite = parse_qs(parsed.query).get("invite", [""])[0]
                if re.fullmatch(r"[A-Za-z0-9_-]+", invite):
                    return raw
    except ValueError:
        pass
    return None
