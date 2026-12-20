"""Standalone Telegram entry point for the site's Mini App."""
import os
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

import httpx


def app_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username:
        raise ValueError("WEBAPP_URL должен содержать публичный HTTPS-адрес сайта")
    params = dict(parse_qsl(parts.query))
    params["mini"] = "1"
    return urlunsplit(parts._replace(query=urlencode(params), fragment=""))


def run():
    env_file = Path(__file__).with_name(".env")
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())
    token = os.environ["MINI_BOT_TOKEN"].strip()
    if not token or token == os.getenv("TELEGRAM_BOT_TOKEN"):
        raise SystemExit("Для отдельного бота нужен собственный MINI_BOT_TOKEN.")
    web_app = {"url": app_url(os.environ["WEBAPP_URL"])}
    button = {"text": "🐾 Открыть «Дай Лапу»", "web_app": web_app}
    with httpx.Client(timeout=40) as client:
        def call(method, **params):
            response = client.post(f"https://api.telegram.org/bot{token}/{method}", json=params)
            if response.status_code in (401, 404, 409):
                raise SystemExit("Проверь MINI_BOT_TOKEN и наличие другого получателя обновлений.")
            if not response.is_success:
                raise RuntimeError(f"Telegram HTTP {response.status_code}")
            return response.json()["result"]

        try:
            call("setChatMenuButton", menu_button={"type": "web_app", **button})
        except (RuntimeError, httpx.HTTPError):
            raise SystemExit("Не удалось установить кнопку Mini App. Проверь WEBAPP_URL.")
        offset = 0
        while True:
            try:
                for update in call("getUpdates", offset=offset, timeout=25, allowed_updates=["message"]):
                    chat = update.get("message", {}).get("chat", {})
                    if chat.get("type") == "private":
                        call("sendMessage", chat_id=chat["id"],
                             text="Открой «Дай Лапу» и выбери роль. В режиме «Пользователь» у тебя будет своя подборка питомцев.",
                             reply_markup={"inline_keyboard": [[button]]})
                    offset = update["update_id"] + 1
            except (RuntimeError, httpx.HTTPError):
                time.sleep(3)


if __name__ == "__main__":
    run()
