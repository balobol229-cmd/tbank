from __future__ import annotations

import os
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx

ROOT = Path(__file__).resolve().parent


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip())


load_dotenv(ROOT / ".env")

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
API_BASE = os.environ.get("DAYLAPU_API_URL", "http://127.0.0.1:8000").rstrip("/")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").strip()

if not BOT_TOKEN:
    print("ERROR: TELEGRAM_BOT_TOKEN is not set in .env", file=sys.stderr)
    sys.exit(1)

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def tg_call(client: httpx.Client, method: str, payload: dict) -> dict:
    r = client.post(f"{TG_API}/{method}", json=payload, timeout=25.0)
    return r.json()


def current_webapp_url() -> str:
    env_file = ROOT / ".env"
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            if raw.startswith("WEBAPP_URL="):
                val = raw.split("=", 1)[1].strip()
                if val:
                    return val
    return WEBAPP_URL


def main_menu_keyboard() -> dict:
    rows = [
        [
            {"text": "🐾 Смотреть питомцев", "callback_data": "browse:0"},
            {"text": "🆕 Новые животные", "callback_data": "newest"},
        ],
        [
            {"text": "📊 Честный отчёт сборов", "callback_data": "charity"},
        ],
    ]
    url = current_webapp_url()
    if url.startswith("https://"):
        mini_url = f"{url.rstrip('/')}/?mini=1"
        rows.append([{"text": "🐾 Открыть Mini App «Дай Лапу»", "web_app": {"url": mini_url}}])
    return {"inline_keyboard": rows}


SPECIES = {"Кошку": "cat", "Собаку": "dog", "Попугая": "parrot",
           "Кролика": "rabbit", "Грызуна": "rodent", "Всех": "any"}
CITIES = ["Минск", "Брест", "Гродно", "Гомель", "Витебск", "Могилёв"]
PROFILE_DB = ROOT / "data" / "telegram.db"


def registration(client: httpx.Client, chat_id: int, text: str) -> bool:
    """Handle only private onboarding messages. Fall through to the existing menu."""
    def ask(prompt, choices):
        rows = [[{"text": label} for label in choices[i:i+2]] for i in range(0, len(choices), 2)]
        tg_call(client, "sendMessage", {
            "chat_id": chat_id, "text": prompt,
            "reply_markup": {"keyboard": rows, "resize_keyboard": True, "one_time_keyboard": True},
        })
        return True

    command = text.split("@", 1)[0].split(" ", 1)[0]
    if command.startswith("/") and command not in ("/start", "/settings"):
        return False

    PROFILE_DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(PROFILE_DB) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS profiles (
            chat_id INTEGER PRIMARY KEY, account TEXT DEFAULT (lower(hex(randomblob(16)))),
            species TEXT, city TEXT, draft TEXT)""")
        db.execute("INSERT OR IGNORE INTO profiles(chat_id) VALUES (?)", (chat_id,))
        account, species, city, draft = db.execute(
            "SELECT account, species, city, draft FROM profiles WHERE chat_id=?", (chat_id,)
        ).fetchone()
        if command == "/settings" or (command == "/start" and not species):
            db.execute("UPDATE profiles SET draft='' WHERE chat_id=?", (chat_id,))
            db.commit()
            return ask("🐾 Кого ты хочешь найти?", list(SPECIES))
        if command == "/start":
            db.execute("UPDATE profiles SET draft=NULL WHERE chat_id=?", (chat_id,))
        elif draft is None:
            return False
        elif text in SPECIES:
            db.execute("UPDATE profiles SET draft=? WHERE chat_id=?", (SPECIES[text], chat_id))
            db.commit()
            return ask("Из какого ты города?", [*CITIES, "Другой город", "Все города"])
        elif not draft:
            return ask("Выбери питомца кнопкой ниже.", list(SPECIES))
        elif text == "Другой город":
            return ask("Напиши название города.", ["Все города"])
        elif not (2 <= len(text) <= 64 and any(c.isalpha() for c in text)
                  and all(c.isalpha() or c in " -'’." for c in text)):
            return ask("Введи название города или выбери из списка.", CITIES)
        else:
            city = "Любой" if text == "Все города" else " ".join(text.split()).title()
            species = draft
            db.execute("UPDATE profiles SET species=?, city=?, draft=NULL WHERE chat_id=?",
                       (species, city, chat_id))

    label = next(name for name, value in SPECIES.items() if value == species)
    menu = main_menu_keyboard()
    rows = menu["inline_keyboard"]
    info = f"🐾 Твой выбор — {label.lower()} · {city if city != 'Любой' else 'Все города'}"
    cur_url = current_webapp_url()
    if species not in ("cat", "dog", "any"):
        info += "\nПока в каталоге только кошки и собаки. Можно изменить выбор."
    elif cur_url.startswith("https://"):
        uid = "tg_" + account
        try:
            endpoint = f"{API_BASE}/api/profile/{uid}"
            profile = client.get(endpoint).raise_for_status().json()
            profile.update(city=city, preferred_species=species)
            client.put(endpoint, json=profile).raise_for_status()
        except (httpx.HTTPError, ValueError):
            info += "\nПодборка временно недоступна. Повтори /start позже."
        else:
            separator = "&" if "?" in cur_url else "?"
            url = cur_url + separator + urlencode({"mini": "1", "adome": uid})
            rows.insert(0, [{"text": "🐾 Начать поиск", "web_app": {"url": url}}])
    rows.append([{"text": "Изменить предпочтения", "callback_data": "preferences"}])
    tg_call(client, "sendMessage", {"chat_id": chat_id, "text": info, "reply_markup": menu})
    return True


def format_age(months: int) -> str:
    if months < 12:
        return f"{months} мес."
    yrs = round(months / 12, 1)
    return f"{int(yrs) if yrs.is_integer() else yrs} г."


def send_pet_card(client: httpx.Client, chat_id: int, idx: int) -> None:
    try:
        items = client.get(f"{API_BASE}/api/catalog", timeout=5.0).json().get("items", [])
    except Exception:
        tg_call(client, "sendMessage", {"chat_id": chat_id, "text": "⚠️ Бэкенд «Дай Лапу» временно недоступен."})
        return

    if not items:
        tg_call(client, "sendMessage", {"chat_id": chat_id, "text": "В каталоге пока нет питомцев."})
        return

    idx = idx % len(items)
    row = items[idx]
    pet = row["pet"]
    raised = row.get("donations_raised", 0)
    goal = row.get("donation_goal", 100)
    species = "Собака" if pet["species"] == "dog" else "Кошка"
    health = {"healthy": "Здоров", "minor_needs": "Лёгкий уход", "special_needs": "Особенный"}.get(
        pet["health_status"], pet["health_status"]
    )

    text = (
        f"🐾 <b>{pet['name']}</b> ({species}, {format_age(pet['age_months'])})\n"
        f"📍 {pet['city']} · 🏠 {pet['shelter_name']}\n"
        f"🩺 {health} · Порода: {pet['breed']}\n\n"
        f"{pet['description']}\n\n"
        f"💝 Собрано на уход: <b>{raised:.0f} / {goal:.0f} BYN</b>\n"
        f"<i>Карточка {idx + 1} из {len(items)}</i>"
    )
    kb = {
        "inline_keyboard": [
            [
                {"text": "🏠 Забрать в семью", "callback_data": f"adopt:{pet['id']}"},
                {"text": "💝 Помочь 25 BYN", "callback_data": f"donate:{pet['id']}"},
            ],
            [
                {"text": "⬅️ Назад", "callback_data": f"browse:{(idx - 1) % len(items)}"},
                {"text": "➡️ Следующий", "callback_data": f"browse:{(idx + 1) % len(items)}"},
            ],
            [{"text": "📋 Главное меню", "callback_data": "menu"}],
        ]
    }

    photo_path = None
    img_url = pet.get("image_url") or ""
    if img_url.startswith("/static/"):
        candidate = ROOT / "app" / img_url.lstrip("/")
        if candidate.exists():
            photo_path = candidate

    if photo_path is not None:
        with photo_path.open("rb") as f:
            client.post(
                f"{TG_API}/sendPhoto",
                data={
                    "chat_id": str(chat_id),
                    "caption": text,
                    "parse_mode": "HTML",
                    "reply_markup": httpx._utils.to_str(
                        __import__("json").dumps(kb, ensure_ascii=False)
                    ),
                },
                files={"photo": (photo_path.name, f, "image/jpeg")},
                timeout=20.0,
            )
    else:
        tg_call(
            client,
            "sendMessage",
            {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "reply_markup": kb},
        )


def send_charity_report(client: httpx.Client, chat_id: int) -> None:
    try:
        s = client.get(f"{API_BASE}/api/charity/summary", timeout=5.0).json()
    except Exception:
        tg_call(client, "sendMessage", {"chat_id": chat_id, "text": "⚠️ Не удалось загрузить отчёт."})
        return

    cats = "\n".join(
        f"• {c['category']}: собрано <b>{c['donated']:.0f}</b> / потрачено <b>{c['spent']:.0f} BYN</b>"
        for c in s.get("by_category", [])
    )
    totals = s.get("platform_totals", {})
    text = (
        f"📊 <b>Честный отчёт «Дай Лапу»</b>\n\n"
        f"💚 Собрано всего: <b>{s['total_donated']:.0f} BYN</b> ({s['donations_count']} переводов)\n"
        f"🧾 Потрачено с чеками: <b>{s['total_spent']:.0f} BYN</b> ({s['expenses_count']} расходов)\n"
        f"💰 Остаток в фонде: <b>{s['balance']:.0f} BYN</b>\n\n"
        f"<b>По категориям:</b>\n{cats}\n\n"
        f"🐾 Питомцев в каталоге: <b>{totals.get('pets_count', 0)}</b> · Мэтчей: <b>{totals.get('matched_count', 0)}</b>"
    )
    tg_call(
        client,
        "sendMessage",
        {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "reply_markup": main_menu_keyboard()},
    )


def run_bot() -> None:
    with httpx.Client() as client:
        me = tg_call(client, "getMe", {})
        if not me.get("ok"):
            print("Failed to authenticate bot:", me, file=sys.stderr)
            sys.exit(1)
        username = me["result"].get("username", "bot")
        print(f"Telegram bot @{username} started (API: {API_BASE})", flush=True)

        # Remove any stale webhook so long-polling works cleanly
        tg_call(client, "deleteWebhook", {"drop_pending_updates": False})

        known_pet_ids: set[str] = set()
        try:
            init_pets = client.get(f"{API_BASE}/api/pets", timeout=5.0).json().get("items", [])
            known_pet_ids = {item["pet"]["id"] for item in init_pets}
        except Exception:
            pass

        subscribed_chats: set[int] = set()
        offset = 0
        last_poll_pets = time.time()

        while True:
            try:
                upd = client.get(
                    f"{TG_API}/getUpdates",
                    params={"timeout": 15, "offset": offset},
                    timeout=22.0,
                ).json()
                for item in upd.get("result", []):
                    offset = max(offset, item["update_id"] + 1)

                    if "message" in item:
                        msg = item["message"]
                        chat_id = msg["chat"]["id"]
                        subscribed_chats.add(chat_id)
                        text = (msg.get("text") or "").strip()

                        if msg["chat"]["type"] == "private" and registration(client, chat_id, text):
                            continue
                        if text.startswith("/start") or text.startswith("/menu"):
                            tg_call(
                                client,
                                "sendMessage",
                                {
                                    "chat_id": chat_id,
                                    "text": (
                                        "🐾 <b>Добро пожаловать в «Дай Лапу»!</b>\n\n"
                                        "Здесь можно выбрать питомца из приюта, отметить желание забрать его в семью, "
                                        "сделать пожертвование и посмотреть честный отчёт сборов.\n\n"
                                        "Я также автоматически пришлю уведомление, когда на сайте появится новый питомец!"
                                    ),
                                    "parse_mode": "HTML",
                                    "reply_markup": main_menu_keyboard(),
                                },
                            )
                        elif text.startswith("/pets"):
                            send_pet_card(client, chat_id, 0)
                        elif text.startswith("/report"):
                            send_charity_report(client, chat_id)
                        else:
                            tg_call(
                                client,
                                "sendMessage",
                                {
                                    "chat_id": chat_id,
                                    "text": "Выберите действие в меню ниже 👇",
                                    "reply_markup": main_menu_keyboard(),
                                },
                            )

                    elif "callback_query" in item:
                        cb = item["callback_query"]
                        cb_id = cb["id"]
                        chat_id = cb["message"]["chat"]["id"]
                        subscribed_chats.add(chat_id)
                        user_name = cb["from"].get("first_name") or "Гость Telegram"
                        data = cb.get("data", "")

                        tg_call(client, "answerCallbackQuery", {"callback_query_id": cb_id})

                        if data == "preferences" and cb["message"]["chat"]["type"] == "private":
                            registration(client, chat_id, "/settings")
                        elif data == "menu":
                            tg_call(
                                client,
                                "sendMessage",
                                {"chat_id": chat_id, "text": "Главное меню «Дай Лапу» 👇", "reply_markup": main_menu_keyboard()},
                            )
                        elif data.startswith("browse:"):
                            idx = int(data.split(":", 1)[1])
                            send_pet_card(client, chat_id, idx)
                        elif data == "newest":
                            send_pet_card(client, chat_id, 0)
                        elif data == "charity":
                            send_charity_report(client, chat_id)
                        elif data.startswith("adopt:"):
                            pet_id = data.split(":", 1)[1]
                            resp = client.post(
                                f"{API_BASE}/api/swipe",
                                json={"user_id": f"tg_{chat_id}", "pet_id": pet_id, "action": "like"},
                                timeout=8.0,
                            ).json()
                            tg_call(
                                client,
                                "sendMessage",
                                {
                                    "chat_id": chat_id,
                                    "text": f"🏠 <b>Заявка «Забрать в семью» отправлена!</b>\n{resp.get('match_message', 'Приют получил ваш отклик и свяжется с вами.')}",
                                    "parse_mode": "HTML",
                                    "reply_markup": main_menu_keyboard(),
                                },
                            )
                        elif data.startswith("donate:"):
                            pet_id = data.split(":", 1)[1]
                            resp = client.post(
                                f"{API_BASE}/api/donations",
                                json={
                                    "pet_id": pet_id,
                                    "donor_name": f"{user_name} (Telegram)",
                                    "amount": 25.0,
                                    "category": "Корм",
                                    "comment": "Помощь из Telegram-бота @Adome67bot",
                                },
                                timeout=8.0,
                            ).json()
                            total = resp.get("charity_summary", {}).get("total_donated", 0)
                            tg_call(
                                client,
                                "sendMessage",
                                {
                                    "chat_id": chat_id,
                                    "text": f"💝 Спасибо, <b>{user_name}</b>! Пожертвование <b>25 BYN</b> сохранено в БД.\nОбщий сбор платформы: <b>{total:.0f} BYN</b>.",
                                    "parse_mode": "HTML",
                                    "reply_markup": main_menu_keyboard(),
                                },
                            )

                # Notify subscribed chats whenever a new pet is added on the website
                if subscribed_chats and (time.time() - last_poll_pets) >= 8.0:
                    last_poll_pets = time.time()
                    try:
                        cur_pets = client.get(f"{API_BASE}/api/pets", timeout=5.0).json().get("items", [])
                        for row in cur_pets:
                            p = row["pet"]
                            if p["id"] not in known_pet_ids:
                                known_pet_ids.add(p["id"])
                                for cid in list(subscribed_chats):
                                    tg_call(
                                        client,
                                        "sendMessage",
                                        {
                                            "chat_id": cid,
                                            "text": (
                                                f"🆕 <b>Новый питомец в приюте!</b>\n"
                                                f"🐾 <b>{p['name']}</b> ({format_age(p['age_months'])}, {p['city']})\n"
                                                f"🏠 {p['shelter_name']}\n\n{p['description']}"
                                            ),
                                            "parse_mode": "HTML",
                                            "reply_markup": {
                                                "inline_keyboard": [[
                                                    {"text": "🏠 Забрать в семью", "callback_data": f"adopt:{p['id']}"},
                                                    {"text": "💝 Помочь 25 BYN", "callback_data": f"donate:{p['id']}"},
                                                ]]
                                            },
                                        },
                                    )
                    except Exception:
                        pass
            except Exception as exc:
                print(f"Bot loop warning: {exc}", flush=True)
                time.sleep(2.0)


if __name__ == "__main__":
    run_bot()
