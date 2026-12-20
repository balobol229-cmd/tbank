from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / ".env"
ROTATE_SECONDS = 9 * 60  # Перезапуск каждые 9 минут (до 10-минутного лимита serveo.net)
URL_RE = re.compile(r"https://[a-zA-Z0-9.-]+\.serveousercontent\.com")


def read_token() -> str:
    if not ENV_PATH.exists():
        return ""
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if line.startswith("TELEGRAM_BOT_TOKEN="):
            return line.split("=", 1)[1].strip()
    return ""


def update_env_and_telegram(url: str) -> None:
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
        out = []
        found = False
        for line in lines:
            if line.startswith("WEBAPP_URL="):
                out.append(f"WEBAPP_URL={url}")
                found = True
            else:
                out.append(line)
        if not found:
            out.append(f"WEBAPP_URL={url}")
        ENV_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")

    token = read_token()
    if not token:
        return
    mini_url = f"{url}/?mini=1&v={int(time.time())}"
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{token}/setChatMenuButton",
            json={"menu_button": {"type": "web_app", "text": "🐾 Дай Лапу", "web_app": {"url": mini_url}}},
            timeout=10.0,
        )
        print(f"[serveo_keeper] Updated Telegram button -> {mini_url} ({r.status_code})", flush=True)
    except Exception as exc:
        print(f"[serveo_keeper] setChatMenuButton error: {exc}", flush=True)


def run_forever() -> None:
    print("[serveo_keeper] Starting auto-rotating serveo.net tunnel (every 9 min)...", flush=True)
    while True:
        proc = subprocess.Popen(
            [
                "ssh",
                "-T",
                "-o", "StrictHostKeyChecking=no",
                "-o", "ServerAliveInterval=30",
                "-o", "ExitOnForwardFailure=yes",
                "-R", "80:127.0.0.1:8000",
                "serveo.net",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        started_at = time.time()
        got_url = False

        try:
            assert proc.stdout is not None
            while True:
                if proc.poll() is not None:
                    break
                if time.time() - started_at >= ROTATE_SECONDS:
                    print("[serveo_keeper] 9 minutes reached, rotating tunnel...", flush=True)
                    break

                if not got_url:
                    line = proc.stdout.readline()
                    if not line:
                        time.sleep(0.2)
                        continue
                    m = URL_RE.search(line)
                    if m:
                        url = m.group(0)
                        got_url = True
                        print(f"[serveo_keeper] Live URL: {url}", flush=True)
                        update_env_and_telegram(url)
                else:
                    time.sleep(2.0)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()

        time.sleep(1.5)


if __name__ == "__main__":
    try:
        run_forever()
    except KeyboardInterrupt:
        sys.exit(0)
