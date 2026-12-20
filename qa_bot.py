#!/usr/bin/env python3
"""QA-бот «Дай Лапу» — отдельный Telegram-бот для ручной проверки всех функций приложения.

Запуск: QA_BOT_TOKEN=<токен> QA_API_URL=http://127.0.0.1:18080 python3 qa_bot.py
Бот работает через long-polling Telegram Bot API и вызывает реальный HTTP API приложения
(DayLapu.Api), показывая ответы как есть: статус, поля, ошибки валидации.
"""
from __future__ import annotations

import html
import json
import os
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

BOT_TOKEN = os.environ.get("QA_BOT_TOKEN", "").strip()
API_BASE = (
    os.environ.get("QA_API_URL")
    or os.environ.get("DAYLAPU_API_URL")
    or "http://127.0.0.1:18080"
).rstrip("/")

if not BOT_TOKEN:
    print("ERROR: QA_BOT_TOKEN не задан в .env (или переменных окружения)", file=sys.stderr)
    sys.exit(1)

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"
client = httpx.Client(timeout=60.0)

CATEGORIES = ["Корм", "Лечение", "Передержка", "Стерилизация"]
DEMO_PASSWORD = "demo123"
DEMO_ACCOUNTS = {"user": "user@daylapu.by", "shelter": "shelter@daylapu.by", "admin": "admin@daylapu.by"}
HEALTH_RU = {"healthy": "здоров", "minor_needs": "лёгкие нужды", "special_needs": "особый уход", "all": "все"}
AGE_RU = {"young": "до года", "adult": "1–5 лет", "senior": "5+ лет", "all": "все"}
SORT_RU = {"risk_desc": "риск ↓", "days_desc": "дней в приюте ↓", "age_asc": "возраст ↑", "raised_asc": "сборы ↑"}

SESSIONS: dict[int, dict] = {}


def sess(chat_id: int) -> dict:
    s = SESSIONS.get(chat_id)
    if s is None:
        s = {
            "user_id": "demo_user",
            "mode": "fair",
            "alpha": 0.35,
            "beta": 0.14,
            "auth_token": None,
            "auth_user": None,
            "await": None,
            "wiz": None,
            "cat": {"species": "all", "health_status": "all", "age_group": "all", "city": "all", "q": "", "sort": "risk_desc", "page": 0},
            "rec": None,
            "rec_idx": 0,
            "don": None,
            "exp": None,
            "owner_filter": "pending",
            "sim": {"n_users": 300, "swipes": 7, "alpha": 0.35, "beta": 0.18},
        }
        SESSIONS[chat_id] = s
    return s


# ---------------- Telegram helpers ----------------

def tg(method: str, **params):
    try:
        return client.post(f"{TG_API}/{method}", json=params).json()
    except Exception as exc:  # network hiccup
        print(f"[tg] {method} error: {exc}", file=sys.stderr)
        return {"ok": False, "description": str(exc)}


def btn(text: str, data: str) -> dict:
    return {"text": text[:64], "callback_data": data[:64]}


def kb(rows: list[list[dict]]) -> dict:
    return {"inline_keyboard": rows}


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=False)


def clip(text: str, limit: int = 4050) -> str:
    return text if len(text) <= limit else text[: limit - 16] + "\n… (обрезано)"


def ui(chat_id: int, message_id, text: str, markup=None):
    """Edit message in place if possible, otherwise send a new one."""
    text = clip(text)
    if message_id:
        data = tg("editMessageText", chat_id=chat_id, message_id=message_id, text=text,
                  reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True)
        if data.get("ok") or "message is not modified" in str(data.get("description", "")):
            return message_id
    data = tg("sendMessage", chat_id=chat_id, text=text, reply_markup=markup,
              parse_mode="HTML", disable_web_page_preview=True)
    return (data.get("result") or {}).get("message_id")


def send(chat_id: int, text: str, markup=None):
    return ui(chat_id, None, text, markup)


def answer_cb(cb_id: str, text: str = "") -> None:
    tg("answerCallbackQuery", callback_query_id=cb_id, text=text[:190])


# ---------------- API helpers ----------------

def api(s: dict, method: str, path: str, params=None, payload=None, with_token: bool = True):
    headers = {}
    if with_token and s.get("auth_token"):
        headers["Authorization"] = f"Bearer {s['auth_token']}"
    try:
        r = client.request(method, API_BASE + path, params=params, json=payload, headers=headers, timeout=60.0)
    except Exception as exc:
        return {"error": "network_error", "detail": str(exc)}, 0
    try:
        data = r.json()
    except Exception:
        data = {"raw": r.text[:500]}
    return data, r.status_code


def api_err(data, status: int) -> str:
    if isinstance(data, dict):
        return f"HTTP {status} · {data.get('error', 'error')}: {data.get('detail', data.get('raw', ''))}"
    return f"HTTP {status}: {str(data)[:300]}"


def fmt_money(value) -> str:
    try:
        return f"{float(value or 0):.2f} BYN"
    except Exception:
        return f"{value} BYN"


def fmt_age(months) -> str:
    m = int(months or 0)
    if m < 12:
        return f"{m} мес."
    y = round(m / 12 * 10) / 10
    return f"{y:g} г."


def pet_icon(pet: dict) -> str:
    return "🐶" if pet.get("species") == "dog" else "🐱"


def fmt_summary(summary: dict) -> str:
    lines = [
        f"💰 Собрано: <b>{fmt_money(summary.get('total_donated'))}</b> · потрачено {fmt_money(summary.get('total_spent'))} · баланс {fmt_money(summary.get('balance'))}",
        f"Пожертвований: {summary.get('donations_count')} · расходов: {summary.get('expenses_count')}",
        "",
        "По категориям:",
    ]
    for row in summary.get("by_category") or []:
        lines.append(f"• {esc(row.get('category'))}: собрано {fmt_money(row.get('donated'))} · потрачено {fmt_money(row.get('spent'))} · баланс {fmt_money(row.get('balance'))}")
    lines.append("")
    lines.append("Последние пожертвования:")
    for don in (summary.get("recent_donations") or [])[:5]:
        lines.append(f"• {esc(don.get('created_at'))} — {esc(don.get('donor_name'))} → {esc(don.get('pet_name'))}: {fmt_money(don.get('amount'))} ({esc(don.get('category'))})")
    lines.append("Последние расходы:")
    for exp in (summary.get("recent_expenses") or [])[:5]:
        lines.append(f"• {esc(exp.get('spent_at'))} — {esc(exp.get('title'))} ({esc(exp.get('category'))}): {fmt_money(exp.get('amount'))} [{esc(exp.get('pet_name'))}]")
    t = summary.get("platform_totals") or {}
    lines += ["", f"Платформа: питомцев {t.get('pets_count')} · уязвимых {t.get('vulnerable_count')} · мэтчей {t.get('matched_count')} · pending {t.get('pending_count')} · помогает {t.get('total_helps')}"]
    return "\n".join(lines)


def flatten(obj, prefix: str = "", out: dict | None = None) -> dict:
    out = out if out is not None else {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, (dict, list)) and len(out) < 40:
                flatten(v, key, out)
            else:
                out[key] = v
    elif isinstance(obj, list):
        out[prefix] = f"[{len(obj)} элементов]"
    else:
        out[prefix] = obj
    return out


# ---------------- Main menu ----------------

def clear_transient(s: dict) -> None:
    s["await"] = None
    s["wiz"] = None


def show_menu(chat_id: int, msg_id=None):
    s = sess(chat_id)
    user_line = s["user_id"]
    if s.get("auth_user"):
        u = s["auth_user"]
        user_line += f" ({u.get('name')}, {u.get('role')})"
    text = (
        "🧪 <b>QA-бот «Дай Лапу»</b>\n"
        f"API: <code>{esc(API_BASE)}</code>\n"
        f"Пользователь: <code>{esc(user_line)}</code>\n"
        f"Лента: <b>{s['mode']}</b> · α={s['alpha']} · β={s['beta']}\n\n"
        "Выбери раздел для проверки:"
    )
    rows = [
        [btn("🐾 Каталог", "m:catalog"), btn("📱 Лента и свайпы", "m:feed")],
        [btn("👤 Анкета", "m:profile"), btn("🎭 Вкусовой портрет", "m:portrait")],
        [btn("💝 Донат", "m:donate"), btn("🧾 Расход", "m:expense")],
        [btn("📊 Отчёт о сборах", "m:charity"), btn("🏠 Кабинет хозяина", "m:owner")],
        [btn("💬 Чаты", "m:chats"), btn("➕ Добавить питомца", "m:addpet")],
        [btn("🤖 A/B симуляция", "m:sim"), btn("📈 Kaggle-отчёт", "m:kaggle")],
        [btn("🔐 Авторизация", "m:auth"), btn("♻️ Сброс сессии", "m:reset")],
        [btn("❤️ Health-check", "m:health"), btn("⚙️ Настройки ленты", "rec:settings")],
    ]
    return ui(chat_id, msg_id, text, kb(rows))


# ---------------- Catalog & pet card ----------------

def show_catalog(chat_id: int, msg_id=None):
    s = sess(chat_id)
    f = s["cat"]
    params = {k: v for k, v in f.items() if k != "page"}
    data, status = api(s, "GET", "/api/catalog", params=params)
    if status != 200:
        return ui(chat_id, msg_id, "❌ Ошибка каталога: " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    items = data.get("items") or []
    per = 5
    pages = max(1, (len(items) + per - 1) // per)
    f["page"] = max(0, min(f["page"], pages - 1))
    page_items = items[f["page"] * per:(f["page"] + 1) * per]
    lines = [
        f"🐾 <b>Каталог</b> · найдено: {data.get('total', len(items))}",
        f"Вид: {f['species']} · здоровье: {f['health_status']} · возраст: {f['age_group']} · сорт: {SORT_RU.get(f['sort'], f['sort'])}"
        + (f" · поиск: «{esc(f['q'])}»" if f["q"] else ""),
        f"Страница {f['page'] + 1}/{pages}",
        "",
    ]
    rows: list[list[dict]] = []
    for row in page_items:
        pet = row["pet"]
        risk = round(float(row.get("risk_score", 0)) * 100)
        icon = pet_icon(pet)
        label = f"{icon} {pet['name']} · {pet['age_months']} мес · риск {risk}%"
        rows.append([btn(label, f"pet:{pet['id']}")])
        lines.append(
            f"{icon} <b>{esc(pet['name'])}</b>, {fmt_age(pet['age_months'])} · {esc(pet['breed'])} · {esc(pet['city'])} · "
            f"риск {risk}%{' · ★ vulnerable' if row.get('is_vulnerable') else ''} · в приюте {pet.get('days_in_shelter')} дн."
        )
    if not page_items:
        lines.append("Ничего не найдено.")
    rows.append([
        btn(f"Вид: {f['species']}", "cf:species"),
        btn(f"Здоровье: {f['health_status']}", "cf:health"),
        btn(f"Возраст: {f['age_group']}", "cf:age"),
        btn(f"Сорт: {SORT_RU.get(f['sort'], f['sort'])}", "cf:sort"),
    ])
    rows.append([btn("◀", "cf:prev"), btn(f"{f['page'] + 1}/{pages}", "cf:noop"), btn("▶", "cf:next"), btn("🔄", "cf:refresh")])
    rows.append([btn("🔎 Поиск по тексту", "cf:q"), btn("✖ Сбросить всё", "cf:reset")])
    rows.append([btn("🏠 Меню", "menu")])
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


def show_pet(chat_id: int, msg_id, pet_id: str):
    s = sess(chat_id)
    data, status = api(s, "GET", f"/api/pets/{pet_id}")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🐾 Каталог", "m:catalog"), btn("🏠 Меню", "menu")]]))
    p = data["pet"]
    icon = pet_icon(p)
    risk = round(float(data.get("risk_score", 0)) * 100)
    lines = [
        f"{icon} <b>{esc(p['name'])}</b>, {fmt_age(p['age_months'])} · {'♂' if p.get('gender') == 'male' else '♀'}",
        f"ID: <code>{esc(p['id'])}</code>",
        f"{esc(p.get('breed'))} · {esc(p.get('size'))} · окрас: {esc(p.get('color'))} · {esc(p.get('city'))}",
        f"Приют: {esc(p.get('shelter_name'))} · {esc(p.get('curator_contact'))}",
        f"Здоровье: {esc(p.get('health_status'))}" + (f" — {esc(p.get('special_needs_note'))}" if p.get("special_needs_note") else ""),
        f"В приюте: {p.get('days_in_shelter')} дн. · энергия {p.get('energy_level')}/5 · один до {p.get('alone_hours_max')} ч · опыт {p.get('experience_needed')}/3",
        f"Дети: {'да' if p.get('kids_ok') else 'нет'} · другие питомцы: {'да' if p.get('other_pets_ok') else 'нет'} · квартира: {'да' if p.get('apartment_ok') else 'нет'} · привит: {'да' if p.get('vaccinated') else 'нет'} · стерилизован: {'да' if p.get('sterilized') else 'нет'}",
        "",
        f"Риск долгого ожидания: <b>{risk}%</b>" + (" · ★ Второй шанс" if data.get("is_vulnerable") else ""),
        "Факторы риска: " + (", ".join(data.get("risk_factors") or []) or "—"),
        f"Сбор: {fmt_money(data.get('donations_raised'))} / {fmt_money(data.get('donation_goal'))}",
        "",
        f"Описание: {esc(p.get('description'))}",
    ]
    rows = [
        [btn("💝 Донат питомцу", f"donate:{pet_id}"), btn("✏️ Изменить", f"edit:{pet_id}")],
        [btn("🗑 Удалить", f"del:{pet_id}"), btn("📱 Свайп в ленте", "m:feed")],
        [btn("🐾 Каталог", "cf:refresh"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


EDIT_FIELDS = {
    "name": ("Имя", "text"),
    "breed": ("Порода", "text"),
    "age": ("Возраст (мес)", "int"),
    "health": ("Здоровье", "cycle"),
    "city": ("Город", "text"),
    "desc": ("Описание", "text"),
}


def show_edit_menu(chat_id: int, msg_id, pet_id: str):
    s = sess(chat_id)
    data, status = api(s, "GET", f"/api/pets/{pet_id}")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    p = data["pet"]
    text = (
        f"✏️ <b>Редактирование</b> · {esc(p['name'])} (<code>{esc(p['id'])}</code>)\n"
        f"PUT /api/pets/{esc(p['id'])}\n\n"
        f"Имя: {esc(p['name'])} · порода: {esc(p['breed'])} · возраст: {p['age_months']} мес\n"
        f"Здоровье: {esc(p['health_status'])} · город: {esc(p['city'])}\n"
        f"Описание: {esc(p['description'])[:300]}"
    )
    rows = [
        [btn("Имя", f"ef:name:{pet_id}"), btn("Порода", f"ef:breed:{pet_id}"), btn("Возраст", f"ef:age:{pet_id}")],
        [btn("Здоровье (цикл)", f"ef:health:{pet_id}"), btn("Город", f"ef:city:{pet_id}")],
        [btn("Описание", f"ef:desc:{pet_id}")],
        [btn("← К карточке", f"pet:{pet_id}"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, text, kb(rows))


def do_edit_health(chat_id: int, msg_id, pet_id: str):
    s = sess(chat_id)
    data, status = api(s, "GET", f"/api/pets/{pet_id}")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    cycle = ["healthy", "minor_needs", "special_needs"]
    cur = data["pet"].get("health_status", "healthy")
    nxt = cycle[(cycle.index(cur) + 1) % len(cycle)] if cur in cycle else cycle[0]
    res, st = api(s, "PUT", f"/api/pets/{pet_id}", payload={"health_status": nxt})
    if st != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(res, st), kb([[btn("← Назад", f"edit:{pet_id}")]]))
    return show_edit_menu(chat_id, msg_id, pet_id)


# ---------------- Feed / recommendations ----------------

def load_recs(s: dict):
    params = {"user_id": s["user_id"], "mode": s["mode"], "alpha": s["alpha"], "beta": s["beta"], "limit": 12}
    return api(s, "GET", "/api/recommendations", params=params)


def open_feed(chat_id: int, msg_id=None):
    s = sess(chat_id)
    clear_transient(s)
    data, status = load_recs(s)
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    s["rec"] = data
    s["rec_idx"] = 0
    return render_feed(chat_id, msg_id)


def render_feed(chat_id: int, msg_id=None):
    s = sess(chat_id)
    data = s.get("rec") or {}
    items = data.get("items") or []
    if not items:
        text = "📱 Лента пуста: все карточки просмотрены или нет кандидатов под фильтры анкеты.\nОбнови ленту, измени анкету или сбрось сессию."
        return ui(chat_id, msg_id, text, kb([[btn("🔄 Обновить", "rec:reload"), btn("♻️ Сброс сессии", "m:reset")], [btn("🏠 Меню", "menu")]]))
    idx = s["rec_idx"] % len(items)
    item = items[idx]
    pet = item["pet"]
    sc = item.get("scores") or {}
    st = data.get("session_stats") or {}
    lines = [
        f"📱 <b>Лента</b> · режим <b>{esc(data.get('mode'))}</b> · α={data.get('alpha')} · β={data.get('beta')}",
        f"Пользователь: <code>{esc(data.get('user_id'))}</code> · открытость: {data.get('openness_effective')} · кандидатов: {data.get('total_candidates')}",
        "",
        f"<b>Карточка {idx + 1} из {len(items)}</b>",
        f"{pet_icon(pet)} <b>{esc(pet['name'])}</b>, {fmt_age(pet['age_months'])} · {esc(pet['breed'])} · {esc(pet['city'])}",
        f"ID: <code>{esc(pet['id'])}</code> · приют: {esc(pet.get('shelter_name'))}",
        f"Score: {sc.get('final_score')} (rel {sc.get('relevance')}, online {sc.get('online_delta')}, risk {sc.get('risk_score')}, open+{sc.get('openness_boost')}, explore+{sc.get('explore_boost')})",
        f"Второй шанс: {'да' if sc.get('is_vulnerable') else 'нет'}" + (" · квота" if sc.get("is_quota_slot") else ""),
        "Почему подходит: " + (" · ".join(item.get("reasons") or []) or "—"),
        "Факторы риска: " + (", ".join(item.get("risk_factors") or []) or "—"),
        f"Показы {item.get('impressions', 0)} · ♥ {item.get('likes', 0)} · ★ {item.get('helps', 0)}",
        "",
        f"Сессия: свайпов {st.get('swipes_count', 0)} · лайков {st.get('likes_count', 0)} · pending {st.get('pending_count', 0)} · помогает {st.get('helps_count', 0)} · openness {st.get('openness_effective')}",
    ]
    if data.get("taste_insights"):
        lines.append("Инсайты вкуса: " + " · ".join(data["taste_insights"]))
    rows = [
        [btn("❤️ Откликнуться", f"sw:like:{pet['id']}"), btn("✕ Пропустить", f"sw:dislike:{pet['id']}"), btn("💝 Помочь", f"sw:help:{pet['id']}")],
        [btn("⏭ Следующая", "rec:next"), btn("🔄 Обновить", "rec:reload"), btn("📄 Подробнее", f"pet:{pet['id']}")],
        [btn("⚙️ Настройки ленты", "rec:settings"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


def show_rec_settings(chat_id: int, msg_id=None):
    s = sess(chat_id)
    text = (
        "⚙️ <b>Настройки ленты</b>\n"
        f"Режим: <b>{s['mode']}</b> (fair — Fair-AI, baseline — CTR)\n"
        f"α (приоритет уязвимым): <b>{s['alpha']}</b>\n"
        f"β (исследование/UCB): <b>{s['beta']}</b>\n"
        f"Пользователь: <code>{esc(s['user_id'])}</code>"
    )
    rows = [
        [btn(f"Режим: {s['mode']} ⇄", "rec:set:mode")],
        [btn(f"α: {s['alpha']}", "rec:set:alpha")],
        [btn(f"β: {s['beta']}", "rec:set:beta")],
        [btn("← К ленте", "rec:reload"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, text, kb(rows))


ALPHA_CYCLE = [0, 0.2, 0.35, 0.5, 0.7, 1.0]
BETA_CYCLE = [0, 0.1, 0.14, 0.3, 0.5]


def cycle_value(cycle: list, value):
    return cycle[(cycle.index(value) + 1) % len(cycle)] if value in cycle else cycle[0]


def handle_swipe(chat_id: int, msg_id, action: str, pet_id: str):
    s = sess(chat_id)
    data, status = api(s, "POST", "/api/swipe", payload={"user_id": s["user_id"], "pet_id": pet_id, "action": action, "mode": s["mode"]})
    if status != 200:
        return ui(chat_id, msg_id, "❌ Свайп не выполнен: " + api_err(data, status), kb([[btn("← К ленте", "rec:reload"), btn("🏠 Меню", "menu")]]))
    pet = data.get("pet") or {}
    icon = {"like": "❤️", "dislike": "✕", "help": "💝"}.get(action, "•")
    st = data.get("session_stats") or {}
    lines = [
        f"{icon} Свайп <b>{esc(action)}</b> по <b>{esc(pet.get('name'))}</b> (<code>{esc(pet.get('id'))}</code>)",
        f"Статус: {data.get('status')} · заявка: {esc(data.get('application_id') or '—')} ({esc(data.get('application_status') or '—')})",
        f"{esc(data.get('match_message') or '')}",
        f"Открытость: {data.get('openness_effective')} (Δ {data.get('openness_change')})",
        f"Сессия: свайпов {st.get('swipes_count', 0)} · лайков {st.get('likes_count', 0)} · pending {st.get('pending_count', 0)} · помогает {st.get('helps_count', 0)} · vulnerable_likes {st.get('vulnerable_likes', 0)}",
    ]
    if data.get("adaptation_checklist"):
        lines.append("Чеклист адаптации: " + "; ".join(data["adaptation_checklist"]))
    rows = [[btn("➡️ Следующая карточка", "rec:reload")]]
    if data.get("application_id"):
        rows.insert(0, [btn("📋 Открыть заявку", f"app:{data['application_id']}")])
    rows.append([btn("🏠 Меню", "menu")])
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


# ---------------- Profile ----------------

PROFILE_CYCLES = {
    "city": ["Минск", "Брест", "Гродно", "Гомель", "Витебск", "Могилёв", "Любой"],
    "preferred_species": ["any", "cat", "dog"],
    "housing": ["apartment", "house"],
    "has_kids": [False, True],
    "has_other_pets": [False, True],
    "hours_away": [2, 4, 6, 8, 10, 12],
    "activity_level": [1, 2, 3, 4, 5],
    "experience_level": [1, 2, 3],
    "openness": [0.3, 0.5, 0.72, 0.85, 1.0],
}


def yn(value) -> str:
    return "да" if value else "нет"


def show_profile(chat_id: int, msg_id=None):
    s = sess(chat_id)
    data, status = api(s, "GET", f"/api/profile/{s['user_id']}")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    p = data
    text = (
        f"👤 <b>Анкета</b> <code>{esc(s['user_id'])}</code>\n"
        f"Город: {esc(p.get('city'))} · вид: {esc(p.get('preferred_species'))} · жильё: {esc(p.get('housing'))}\n"
        f"Дети: {yn(p.get('has_kids'))} · другие питомцы: {yn(p.get('has_other_pets'))}\n"
        f"Часов вне дома: {p.get('hours_away')} · активность: {p.get('activity_level')}/5 · опыт: {p.get('experience_level')}/3\n"
        f"Открытость: {p.get('openness')}\n"
        f"Био: {esc(p.get('bio'))}"
    )
    rows = [
        [btn(f"Город: {p.get('city')}", "pf:city"), btn(f"Вид: {p.get('preferred_species')}", "pf:preferred_species")],
        [btn(f"Жильё: {p.get('housing')}", "pf:housing"), btn(f"Дети: {yn(p.get('has_kids'))}", "pf:has_kids")],
        [btn(f"Питомцы: {yn(p.get('has_other_pets'))}", "pf:has_other_pets"), btn(f"Часы: {p.get('hours_away')}", "pf:hours_away")],
        [btn(f"Активность: {p.get('activity_level')}", "pf:activity_level"), btn(f"Опыт: {p.get('experience_level')}", "pf:experience_level")],
        [btn(f"Открытость: {p.get('openness')}", "pf:openness"), btn("✏️ Био", "pf:bio")],
        [btn("🔄 Обновить", "m:profile"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, text, kb(rows))


def update_profile_field(chat_id: int, msg_id, field: str, value):
    s = sess(chat_id)
    data, status = api(s, "GET", f"/api/profile/{s['user_id']}")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    data[field] = value
    data["user_id"] = s["user_id"]
    res, st = api(s, "PUT", f"/api/profile/{s['user_id']}", payload=data)
    if st != 200:
        return ui(chat_id, msg_id, "❌ PUT профиля: " + api_err(res, st), kb([[btn("← Назад", "m:profile")]]))
    return show_profile(chat_id, msg_id)


# ---------------- Taste portrait ----------------

def show_portrait(chat_id: int, msg_id=None):
    s = sess(chat_id)
    data, status = api(s, "GET", f"/api/taste-portrait/{s['user_id']}")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    lines = [
        f"{esc(data.get('archetype_emoji', '🐾'))} <b>Вкусовой портрет</b> · {esc(data.get('archetype_title'))}",
        f"Уверенность: {esc(data.get('confidence_label'))} · свайпов: {data.get('swipes_count')} · лайков: {data.get('likes_count')} · дизлайков: {data.get('dislikes_count')} · помогает: {data.get('helps_count')}",
        f"Кошки: {data.get('cat_affinity_pct')}% · собаки: {data.get('dog_affinity_pct')}%",
        f"Энергия: {esc(data.get('preferred_energy_label'))} ({data.get('preferred_energy_pct')}%) · размер: {esc(data.get('preferred_size_label'))}",
        f"Открытость: {data.get('openness_pct')}% (Δ {data.get('openness_delta_pct')}%) · доля уязвимых среди лайков: {data.get('vulnerable_like_share_pct')}%",
        "",
        f"Нарратив: {esc(data.get('narrative'))}",
        "",
        "Нравится: " + (", ".join(data.get("likes_traits") or []) or "—"),
        "Не нравится: " + (", ".join(data.get("dislikes_traits") or []) or "—"),
        "",
        "Топ-мэтчи:",
    ]
    for m in data.get("top_matches") or []:
        lines.append(f"• {esc(m.get('name'))} ({m.get('age_months')} мес) · совместимость {m.get('compatibility_pct')}% · риск {m.get('risk_pct')}% — {esc(m.get('why_fit'))}")
    return ui(chat_id, msg_id, "\n".join(lines), kb([[btn("🔄 Обновить", "m:portrait"), btn("🏠 Меню", "menu")]]))


# ---------------- Donations & expenses ----------------

def show_donate_start(chat_id: int, msg_id=None, pet_id=None, pet_name=None):
    s = sess(chat_id)
    s["don"] = {"pet_id": pet_id, "pet_name": pet_name or "Общий фонд приюта", "category": None}
    return show_donate_categories(chat_id, msg_id)


def show_donate_categories(chat_id: int, msg_id=None):
    s = sess(chat_id)
    d = s["don"] or {"pet_id": None, "pet_name": "Общий фонд приюта", "category": None}
    s["don"] = d
    text = (
        "💝 <b>Пожертвование</b> (POST /api/donations)\n"
        f"Получатель: {esc(d['pet_name'])}" + (f" (<code>{esc(d['pet_id'])}</code>)" if d.get("pet_id") else "") + "\n\n"
        "Выбери категорию (допустимые: " + ", ".join(CATEGORIES) + "):"
    )
    rows = [[btn(c, f"dn:cat:{c}") for c in CATEGORIES[i:i + 2]] for i in (0, 2)]
    rows.append([btn("🎯 Общий фонд (без привязки)", "dn:fund")])
    rows.append([btn("🏠 Меню", "menu")])
    return ui(chat_id, msg_id, text, kb(rows))


def show_donate_amounts(chat_id: int, msg_id=None):
    s = sess(chat_id)
    d = s["don"]
    text = (
        "💝 <b>Пожертвование</b>\n"
        f"Получатель: {esc(d['pet_name'])} · категория: <b>{esc(d['category'])}</b>\n\n"
        "Выбери сумму (BYN):"
    )
    rows = [
        [btn("5 BYN", "dn:amt:5"), btn("10 BYN", "dn:amt:10"), btn("25 BYN", "dn:amt:25")],
        [btn("50 BYN", "dn:amt:50"), btn("100 BYN", "dn:amt:100"), btn("✏️ Своя сумма", "dn:custom")],
        [btn("← Назад", "m:donate"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, text, kb(rows))


def submit_donation(chat_id: int, msg_id, amount) -> None:
    s = sess(chat_id)
    d = s["don"] or {}
    payload = {
        "pet_id": d.get("pet_id"),
        "donor_name": "QA-бот",
        "amount": float(amount),
        "category": d.get("category") or "Корм",
        "comment": "Проверка из QA-бота",
    }
    data, status = api(s, "POST", "/api/donations", payload=payload)
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("← Назад", "m:donate"), btn("🏠 Меню", "menu")]]))
    don = data.get("donation") or {}
    summary = data.get("charity_summary") or {}
    text = (
        "✅ <b>Пожертвование создано</b>\n"
        f"ID: <code>{esc(don.get('id'))}</code> · {esc(don.get('donor_name'))} → {esc(don.get('pet_name'))}\n"
        f"Сумма: <b>{fmt_money(don.get('amount'))}</b> · категория: {esc(don.get('category'))} · {esc(don.get('created_at'))}\n\n"
        f"Итого: собрано {fmt_money(summary.get('total_donated'))} · потрачено {fmt_money(summary.get('total_spent'))} · баланс {fmt_money(summary.get('balance'))}"
    )
    rows = [[btn("💝 Ещё донат", "m:donate"), btn("📊 Отчёт", "m:charity")], [btn("🏠 Меню", "menu")]]
    return ui(chat_id, msg_id, text, kb(rows))


def show_expense_categories(chat_id: int, msg_id=None):
    s = sess(chat_id)
    clear_transient(s)
    s["exp"] = {}
    text = "🧾 <b>Расход</b> (POST /api/charity/expenses)\n\nВыбери категорию:"
    rows = [[btn(c, f"ex:cat:{c}") for c in CATEGORIES[i:i + 2]] for i in (0, 2)]
    rows.append([btn("🏠 Меню", "menu")])
    return ui(chat_id, msg_id, text, kb(rows))


def show_expense_amounts(chat_id: int, msg_id=None):
    s = sess(chat_id)
    e = s["exp"] or {}
    text = f"🧾 <b>Расход</b> · категория: <b>{esc(e.get('category'))}</b>\n\nВыбери сумму (BYN):"
    rows = [
        [btn("5 BYN", "ex:amt:5"), btn("10 BYN", "ex:amt:10"), btn("25 BYN", "ex:amt:25")],
        [btn("50 BYN", "ex:amt:50"), btn("✏️ Своя сумма", "ex:custom")],
        [btn("← Назад", "m:expense"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, text, kb(rows))


def submit_expense(chat_id: int, msg_id, title: str) -> None:
    s = sess(chat_id)
    e = s["exp"] or {}
    payload = {"pet_id": None, "category": e.get("category") or "Корм", "title": title[:120],
               "amount": float(e.get("amount") or 0), "receipt_note": "Чек от QA-бота"}
    data, status = api(s, "POST", "/api/charity/expenses", payload=payload)
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("← Назад", "m:expense"), btn("🏠 Меню", "menu")]]))
    exp = data.get("expense") or {}
    summary = data.get("charity_summary") or {}
    text = (
        "✅ <b>Расход создан</b>\n"
        f"ID: <code>{esc(exp.get('id'))}</code> · {esc(exp.get('title'))}\n"
        f"Сумма: <b>{fmt_money(exp.get('amount'))}</b> · категория: {esc(exp.get('category'))} · {esc(exp.get('spent_at'))}\n\n"
        f"Итого: собрано {fmt_money(summary.get('total_donated'))} · потрачено {fmt_money(summary.get('total_spent'))} · баланс {fmt_money(summary.get('balance'))}"
    )
    rows = [[btn("🧾 Ещё расход", "m:expense"), btn("📊 Отчёт", "m:charity")], [btn("🏠 Меню", "menu")]]
    return ui(chat_id, msg_id, text, kb(rows))


def show_charity(chat_id: int, msg_id=None):
    s = sess(chat_id)
    data, status = api(s, "GET", "/api/charity/summary")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    return ui(chat_id, msg_id, "📊 <b>Отчёт о сборах</b> (GET /api/charity/summary)\n\n" + fmt_summary(data),
              kb([[btn("🔄 Обновить", "m:charity"), btn("🏠 Меню", "menu")]]))


# ---------------- Owner cabinet: applications ----------------

def show_owner(chat_id: int, msg_id=None):
    s = sess(chat_id)
    flt = s.get("owner_filter", "pending")
    data, status = api(s, "GET", "/api/applications", params={"user_id": s["user_id"], "status": flt})
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    items = data.get("items") or []
    lines = [
        "🏠 <b>Кабинет хозяина</b> · заявки (GET /api/applications)",
        f"Пользователь: <code>{esc(s['user_id'])}</code> · фильтр: <b>{flt}</b>",
        f"pending: {data.get('pending_count', 0)} · matched: {data.get('matched_count', 0)}",
        "",
    ]
    rows: list[list[dict]] = []
    icons = {"pending": "🟡", "matched": "🟢", "rejected": "🔴"}
    for app in items:
        pet = app.get("pet") or {}
        label = f"{icons.get(app.get('status'), '•')} {app.get('id')} · {pet.get('name')} · {app.get('status')}"
        rows.append([btn(label, f"app:{app.get('id')}")])
        lines.append(f"{icons.get(app.get('status'), '•')} <b>{esc(app.get('id'))}</b> · {pet_icon(pet)} {esc(pet.get('name'))} · {esc(app.get('status'))} · совместимость {app.get('compatibility_score')}")
    if not items:
        lines.append("Заявок с этим фильтром нет. Свайпни «❤️ Откликнуться» в ленте.")
    rows.append([btn("pending", "own:f:pending"), btn("matched", "own:f:matched"), btn("rejected", "own:f:rejected"), btn("all", "own:f:all")])
    rows.append([btn("🔄 Обновить", "m:owner"), btn("🏠 Меню", "menu")])
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


def find_app(s: dict, app_id: str):
    data, status = api(s, "GET", "/api/applications", params={"user_id": s["user_id"], "status": "all"})
    if status != 200:
        return None, data, status
    for app in data.get("items") or []:
        if app.get("id") == app_id:
            return app, data, status
    return None, {"error": "http_error", "detail": f"Заявка {app_id} не найдена"}, 404


def show_app(chat_id: int, msg_id, app_id: str):
    s = sess(chat_id)
    app, data, status = find_app(s, app_id)
    if app is None:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("← Кабинет", "m:owner"), btn("🏠 Меню", "menu")]]))
    pet = app.get("pet") or {}
    prof = app.get("adopter_profile") or {}
    msgs = app.get("messages") or []
    lines = [
        f"📋 <b>Заявка {esc(app.get('id'))}</b>",
        f"Питомец: {pet_icon(pet)} <b>{esc(pet.get('name'))}</b> (<code>{esc(pet.get('id'))}</code>) · {esc(pet.get('city'))}",
        f"Статус: <b>{esc(app.get('status'))}</b> · совместимость {app.get('compatibility_score')} · риск {app.get('risk_score')} · создана {esc(app.get('created_at'))}",
        f"Кандидат: <code>{esc(app.get('user_id'))}</code> · город {esc(prof.get('city'))} · вид {esc(prof.get('preferred_species'))} · активность {prof.get('activity_level')}/5 · часы вне дома {prof.get('hours_away')}",
        "",
        "Плюсы: " + ("; ".join(app.get("fit_highlights") or []) or "—"),
        "Предупреждения: " + ("; ".join(app.get("fit_warnings") or []) or "—"),
        "Обратная связь: " + (esc(app.get("owner_feedback")) or "—"),
        "",
        f"Чеклист адаптации: {esc('; '.join(app.get('adaptation_checklist') or []) or '—')}",
        f"Сообщений в чате: {len(msgs)}" + (" (последнее: " + esc(msgs[-1].get("text"))[:120] + ")" if msgs else ""),
    ]
    rows = [
        [btn("✅ Одобрить", f"dec:approve:{app_id}"), btn("❌ Отклонить", f"dec:reject:{app_id}")],
        [btn("✏️ Одобрить с комментарием", f"decf:approve:{app_id}"), btn("✏️ Отклонить с комментарием", f"decf:reject:{app_id}")],
        [btn("💬 Открыть чат", f"chat:{app_id}"), btn("🧪 Тест чата (ожидаем 403/200)", f"msgtest:{app_id}")],
        [btn("← Кабинет", "m:owner"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


def decide_app(chat_id: int, msg_id, app_id: str, decision: str, feedback: str = ""):
    s = sess(chat_id)
    data, status = api(s, "POST", f"/api/applications/{app_id}/decision", payload={"decision": decision, "feedback": feedback})
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("← К заявке", f"app:{app_id}"), btn("🏠 Меню", "menu")]]))
    text = (
        f"✅ Решение по <code>{esc(app_id)}</code>: <b>{esc(decision)}</b>\n"
        f"Новый статус: <b>{esc(data.get('status'))}</b>\n"
        f"Комментарий: {esc(data.get('owner_feedback'))}"
    )
    rows = [[btn("📋 К заявке", f"app:{app_id}"), btn("🏠 Кабинет", "m:owner")], [btn("🏠 Меню", "menu")]]
    return ui(chat_id, msg_id, text, kb(rows))


# ---------------- Chats ----------------

def show_chats(chat_id: int, msg_id=None):
    s = sess(chat_id)
    data, status = api(s, "GET", f"/api/chats/{s['user_id']}")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    items = data.get("items") or []
    lines = [f"💬 <b>Чаты</b> (GET /api/chats/{esc(s['user_id'])})", "Открываются только по одобренным (matched) заявкам.", ""]
    rows: list[list[dict]] = []
    for app in items:
        pet = app.get("pet") or {}
        msgs = app.get("messages") or []
        rows.append([btn(f"💬 {pet.get('name')} · {app.get('id')} · {len(msgs)} сообщ.", f"chat:{app.get('id')}")])
        lines.append(f"💬 <b>{esc(app.get('id'))}</b> · {pet_icon(pet)} {esc(pet.get('name'))} · сообщений: {len(msgs)}")
    if not items:
        lines.append("Пока нет одобренных заявок. Одобри заявку в «Кабинете хозяина».")
    rows.append([btn("🔄 Обновить", "m:chats"), btn("🏠 Меню", "menu")])
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


def show_chat(chat_id: int, msg_id, app_id: str):
    s = sess(chat_id)
    data, status = api(s, "GET", f"/api/chats/{s['user_id']}")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("← Чаты", "m:chats"), btn("🏠 Меню", "menu")]]))
    app = next((a for a in data.get("items") or [] if a.get("id") == app_id), None)
    if app is None:
        return ui(chat_id, msg_id, f"❌ Чат по заявке {esc(app_id)} не найден среди matched.", kb([[btn("← Чаты", "m:chats"), btn("🏠 Меню", "menu")]]))
    pet = app.get("pet") or {}
    msgs = app.get("messages") or []
    lines = [
        f"💬 <b>Чат {esc(app_id)}</b> · {pet_icon(pet)} {esc(pet.get('name'))} · статус {esc(app.get('status'))}",
        f"Отправитель по умолчанию: <b>{esc(s.get('chat_sender', 'adopter'))}</b>",
        "",
    ]
    for m in msgs[-12:]:
        who = "Вы (кандидат)" if m.get("sender") == "adopter" else esc(m.get("sender_name") or "Хозяин")
        lines.append(f"[{esc(m.get('timestamp'))}] <b>{who}</b>: {esc(m.get('text'))}")
    if not msgs:
        lines.append("Сообщений пока нет.")
    rows = [
        [btn("✏️ Написать как кандидат", f"chatmsg:adopter:{app_id}"), btn("🏠 Написать как хозяин", f"chatmsg:owner:{app_id}")],
        [btn("🔄 Обновить", f"chat:{app_id}"), btn("← Чаты", "m:chats")],
        [btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


# ---------------- Add pet wizard ----------------

DEFAULT_NEW_PET = {
    "species": "dog", "breed": "Метис", "age_months": 24, "size": "medium", "gender": "male",
    "color": "Чёрный", "is_dark_coat": False, "health_status": "healthy", "special_needs_note": "",
    "vaccinated": True, "sterilized": True, "kids_ok": True, "other_pets_ok": True, "apartment_ok": True,
    "energy_level": 3, "alone_hours_max": 8, "experience_needed": 1, "days_in_shelter": 30,
    "photo_count": 2, "city": "Минск", "shelter_name": "Волонтёрская передержка Минск",
    "curator_contact": "@volunteer_minsk", "description": "",
}


def wiz_cancel_kb():
    return kb([[btn("❌ Отмена", "wiz:cancel"), btn("🏠 Меню", "menu")]])


def start_add_pet(chat_id: int, msg_id=None):
    s = sess(chat_id)
    clear_transient(s)
    s["wiz"] = {"step": "name"}
    text = (
        "➕ <b>Новый питомец</b> (1/4)\n"
        "Введи кличку (1–60 символов).\n\n"
        "Дальше: вид → возраст → порода → описание → ML-оценка (POST /api/pets/assist) → публикация (POST /api/pets)."
    )
    return ui(chat_id, msg_id, text, wiz_cancel_kb())


def wiz_species_prompt(chat_id: int, s: dict) -> None:
    s["wiz"]["step"] = "species"
    send(chat_id, f"🐾 <b>Новый питомец: {esc(s['wiz']['name'])}</b> (2/4)\nВыбери вид:",
         kb([[btn("🐱 Кошка", "wiz:species:cat"), btn("🐶 Собака", "wiz:species:dog")], [btn("❌ Отмена", "wiz:cancel"), btn("🏠 Меню", "menu")]]))


def wiz_after_species(chat_id: int, msg_id, species: str):
    s = sess(chat_id)
    if not s.get("wiz") or s["wiz"].get("step") != "species":
        return
    s["wiz"]["species"] = species
    s["wiz"]["step"] = "age"
    text = f"🐾 <b>Новый питомец: {esc(s['wiz']['name'])}</b> (3/4)\nВведи возраст в месяцах (1–240):"
    return ui(chat_id, msg_id, text, wiz_cancel_kb())


def wiz_assist(chat_id: int, msg_id):
    s = sess(chat_id)
    w = s["wiz"]
    payload = dict(DEFAULT_NEW_PET)
    payload.update({
        "name": w["name"], "species": w["species"], "breed": w.get("breed") or "Метис",
        "age_months": int(w["age_months"]), "raw_notes": w.get("description") or "",
    })
    payload.pop("description", None)
    data, status = api(s, "POST", "/api/pets/assist", payload=payload)
    if status != 200:
        s["wiz"] = None
        return ui(chat_id, msg_id, "❌ assist: " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    w["preview"] = data
    w["step"] = "confirm"
    lines = [
        f"🤖 <b>ML-оценка</b> (POST /api/pets/assist) · {esc(w['name'])}",
        f"Риск: <b>{round(float(data.get('risk_score', 0)) * 100)}%</b> · уровень: {esc(data.get('risk_level'))}",
        "Факторы: " + (", ".join(data.get("risk_factors") or []) or "—"),
        "",
        f"Сгенерированное описание: {esc(data.get('generated_description'))}",
        "Теги: " + (", ".join(data.get("recommended_tags") or []) or "—"),
    ]
    rows = [[btn("✅ Опубликовать (POST /api/pets)", "wiz:publish")], [btn("❌ Отмена", "wiz:cancel"), btn("🏠 Меню", "menu")]]
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


def wiz_publish(chat_id: int, msg_id):
    s = sess(chat_id)
    w = s.get("wiz")
    if not w or w.get("step") != "confirm":
        return show_menu(chat_id, msg_id)
    payload = dict(DEFAULT_NEW_PET)
    payload.update({
        "name": w["name"], "species": w["species"], "breed": w.get("breed") or "Метис",
        "age_months": int(w["age_months"]), "description": w.get("description") or "",
    })
    data, status = api(s, "POST", "/api/pets", payload=payload)
    s["wiz"] = None
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    pet = data
    text = (
        "✅ <b>Питомец опубликован</b>\n"
        f"ID: <code>{esc(pet.get('id'))}</code> · {pet_icon(pet)} <b>{esc(pet.get('name'))}</b>, {fmt_age(pet.get('age_months'))}\n"
        f"Порода: {esc(pet.get('breed'))} · город: {esc(pet.get('city'))}\n"
        f"Описание: {esc(pet.get('description'))}"
    )
    rows = [[btn("📄 Открыть карточку", f"pet:{pet.get('id')}"), btn("🐾 Каталог", "m:catalog")], [btn("🏠 Меню", "menu")]]
    return ui(chat_id, msg_id, text, kb(rows))


# ---------------- A/B simulation & Kaggle ----------------

SIM_CYCLES = {
    "n_users": ("пользователей", [100, 200, 300, 500, 1000]),
    "swipes": ("свайпов", [5, 7, 10, 15, 30]),
    "alpha": ("α", [0, 0.2, 0.35, 0.5, 0.7, 1.0]),
    "beta": ("β", [0, 0.1, 0.18, 0.3, 0.5]),
}


def show_sim(chat_id: int, msg_id=None):
    s = sess(chat_id)
    sim = s["sim"]
    text = (
        "🤖 <b>A/B симуляция</b> (POST /api/simulate)\n"
        f"Пользователей: {sim['n_users']} · свайпов на пользователя: {sim['swipes']}\n"
        f"α={sim['alpha']} · β={sim['beta']}\n\n"
        "Нажми «Запустить», чтобы получить Baseline CTR vs Fair-AI метрики."
    )
    rows = [
        [btn(f"Пользователей: {sim['n_users']}", "sim:n"), btn(f"Свайпов: {sim['swipes']}", "sim:s")],
        [btn(f"α: {sim['alpha']}", "sim:a"), btn(f"β: {sim['beta']}", "sim:b")],
        [btn("▶️ Запустить", "sim:run"), btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, text, kb(rows))


def run_sim(chat_id: int, msg_id=None):
    s = sess(chat_id)
    sim = s["sim"]
    tg("sendChatAction", chat_id=chat_id, action="typing")
    data, status = api(s, "POST", "/api/simulate", payload={"n_users": sim["n_users"], "swipes_per_user": sim["swipes"], "alpha": sim["alpha"], "beta": sim["beta"]})
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    def pm(label, m):
        return (f"{label}: Gini {m.get('exposure_gini')} · coverage {m.get('catalog_coverage_pct')}% · "
                f"vuln share {m.get('vulnerable_impression_share_pct')}% · vuln matches {m.get('vulnerable_matches')} · "
                f"like rate {m.get('overall_like_rate_pct')}%")
    lines = [
        "🤖 <b>Результат A/B симуляции</b>",
        f"Параметры: {sim['n_users']} польз. × {sim['swipes']} свайпов · α={sim['alpha']} · β={sim['beta']}",
        "",
        pm("Baseline (CTR)", data.get("baseline") or {}),
        pm("Fair-AI", data.get("fair_ai") or {}),
        "",
        f"Summary: {esc(data.get('summary_text'))}",
        f"Точек Парето: {len(data.get('pareto_curve') or [])}",
    ]
    return ui(chat_id, msg_id, "\n".join(lines), kb([[btn("🔄 Ещё раз", "sim:run"), btn("← Параметры", "m:sim")], [btn("🏠 Меню", "menu")]]))


def show_kaggle(chat_id: int, msg_id=None):
    s = sess(chat_id)
    data, status = api(s, "GET", "/api/kaggle-report")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    lines = ["📈 <b>Kaggle-отчёт</b> (GET /api/kaggle-report)",
             f"is_kaggle_ensemble: {data.get('is_kaggle_ensemble')} · model_source: {esc(data.get('model_source'))}", ""]
    metrics = data.get("metrics")
    if isinstance(metrics, dict):
        for key, val in flatten(metrics).items():
            lines.append(f"• {esc(key)}: {esc(val) if not isinstance(val, (int, float)) else round(val, 4) if isinstance(val, float) else val}")
    if data.get("ab_summary"):
        lines += ["", "ab_summary: <code>" + esc(json.dumps(data["ab_summary"], ensure_ascii=False)[:700]) + "</code>"]
    charts = data.get("charts") or []
    lines += ["", f"Графиков: {len(charts)}"]
    for c in charts:
        lines.append(f"• {esc(c.get('title'))}")
    rows = [[btn("🖼 Прислать графики", "kag:charts"), btn("🔄 Обновить", "m:kaggle")], [btn("🏠 Меню", "menu")]]
    return ui(chat_id, msg_id, "\n".join(lines), kb(rows))


def send_kaggle_charts(chat_id: int, msg_id=None):
    s = sess(chat_id)
    data, status = api(s, "GET", "/api/kaggle-report")
    charts = (data or {}).get("charts") or []
    if not charts:
        return ui(chat_id, msg_id, "Графиков нет.", kb([[btn("🏠 Меню", "menu")]]))
    sent = 0
    for c in charts:
        url = c.get("url") or ""
        try:
            r = client.get(API_BASE + url, timeout=30.0)
            if r.status_code == 200 and r.content:
                files = {"photo": ("chart.png", r.content, "image/png")}
                resp = client.post(f"{TG_API}/sendPhoto", data={"chat_id": str(chat_id), "caption": (c.get("title") or "")[:900]}, files=files, timeout=60.0)
                if resp.json().get("ok"):
                    sent += 1
        except Exception as exc:
            print(f"[kaggle] chart {url}: {exc}", file=sys.stderr)
    return ui(chat_id, msg_id, f"🖼 Отправлено графиков: {sent}/{len(charts)}", kb([[btn("← Назад", "m:kaggle"), btn("🏠 Меню", "menu")]]))


# ---------------- Auth ----------------

def show_auth(chat_id: int, msg_id=None):
    s = sess(chat_id)
    if s.get("auth_user"):
        u = s["auth_user"]
        token = s.get("auth_token") or ""
        text = (
            "🔐 <b>Авторизация</b>\n"
            f"Вошёл как: <b>{esc(u.get('name'))}</b> ({esc(u.get('email'))}) · роль: {esc(u.get('role'))}\n"
            f"user_id: <code>{esc(u.get('id'))}</code>\n"
            f"Токен: <code>{esc(token[:10])}…</code> ({len(token)} симв.)"
        )
    else:
        text = (
            "🔐 <b>Авторизация</b>\n"
            f"Сейчас без входа: user_id <code>{esc(s['user_id'])}</code> (demo-режим)\n"
            "Демо-аккаунты: user@daylapu.by / shelter@daylapu.by / admin@daylapu.by · пароль demo123"
        )
    rows = [
        [btn("👤 user@daylapu.by", "au:login:user"), btn("🏠 shelter@daylapu.by", "au:login:shelter")],
        [btn("🛡 admin@daylapu.by", "au:login:admin"), btn("🔎 GET /api/auth/me", "au:me")],
        [btn("📝 Регистрация", "au:reg"), btn("🚪 Выйти (demo_user)", "au:logout")],
        [btn("🏠 Меню", "menu")],
    ]
    return ui(chat_id, msg_id, text, kb(rows))


def do_login(chat_id: int, msg_id, role: str):
    s = sess(chat_id)
    email = DEMO_ACCOUNTS.get(role)
    if not email:
        return show_auth(chat_id, msg_id)
    data, status = api(s, "POST", "/api/auth/login", payload={"email": email, "password": DEMO_PASSWORD}, with_token=False)
    if status != 200:
        return ui(chat_id, msg_id, "❌ Логин: " + api_err(data, status), kb([[btn("← Назад", "m:auth")]]))
    s["auth_token"] = data.get("token")
    s["auth_user"] = data.get("user")
    s["user_id"] = (data.get("user") or {}).get("id") or s["user_id"]
    return show_auth(chat_id, msg_id)


def do_me(chat_id: int, msg_id):
    s = sess(chat_id)
    data, status = api(s, "GET", "/api/auth/me")
    if status != 200:
        return ui(chat_id, msg_id, "❌ /api/auth/me: " + api_err(data, status), kb([[btn("← Назад", "m:auth")]]))
    u = data.get("user") or {}
    text = f"✅ /api/auth/me\nstatus: {data.get('status')}\nuser: {esc(u.get('name'))} · {esc(u.get('email'))} · {esc(u.get('role'))} · <code>{esc(u.get('id'))}</code>"
    return ui(chat_id, msg_id, text, kb([[btn("← Назад", "m:auth"), btn("🏠 Меню", "menu")]]))


def do_logout(chat_id: int, msg_id):
    s = sess(chat_id)
    s["auth_token"] = None
    s["auth_user"] = None
    s["user_id"] = "demo_user"
    return show_auth(chat_id, msg_id)


# ---------------- Session reset & health ----------------

def show_reset(chat_id: int, msg_id=None):
    s = sess(chat_id)
    text = (
        "♻️ <b>Сброс сессии</b>\n"
        f"POST /api/session/reset?user_id={esc(s['user_id'])}\n\n"
        "Удалит свайпы и заявки этого пользователя, анкета останется."
    )
    return ui(chat_id, msg_id, text, kb([[btn("✅ Сбросить", "reset:ok"), btn("← Отмена", "menu")]]))


def do_reset(chat_id: int, msg_id):
    s = sess(chat_id)
    data, status = api(s, "POST", "/api/session/reset", params={"user_id": s["user_id"]})
    s["rec"] = None
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    return ui(chat_id, msg_id, f"✅ Сессия сброшена: status={data.get('status')} · user_id={esc(data.get('user_id'))}\nПрофиль сохранён.", kb([[btn("🏠 Меню", "menu")]]))


def show_health(chat_id: int, msg_id=None):
    s = sess(chat_id)
    data, status = api(s, "GET", "/api/health")
    if status != 200:
        return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("🏠 Меню", "menu")]]))
    lines = ["❤️ <b>Health-check</b> (GET /api/health)", ""]
    for key, val in flatten(data).items():
        if isinstance(val, (dict, list)):
            val = json.dumps(val, ensure_ascii=False)
        lines.append(f"• {esc(key)}: {esc(val)}")
    return ui(chat_id, msg_id, "\n".join(lines), kb([[btn("🔄 Обновить", "m:health"), btn("🏠 Меню", "menu")]]))


# ---------------- Callback router ----------------

def handle_callback(chat_id: int, msg_id, raw: str, cb_id: str):
    answer_cb(cb_id)
    s = sess(chat_id)
    parts = raw.split(":")
    p = parts[0]

    if p == "menu":
        clear_transient(s)
        return show_menu(chat_id, msg_id)
    if p == "m":
        clear_transient(s)
        section = parts[1] if len(parts) > 1 else ""
        if section == "catalog": return show_catalog(chat_id, msg_id)
        if section == "feed": return open_feed(chat_id, msg_id)
        if section == "profile": return show_profile(chat_id, msg_id)
        if section == "portrait": return show_portrait(chat_id, msg_id)
        if section == "donate": return show_donate_start(chat_id, msg_id)
        if section == "expense": return show_expense_categories(chat_id, msg_id)
        if section == "charity": return show_charity(chat_id, msg_id)
        if section == "owner": return show_owner(chat_id, msg_id)
        if section == "chats": return show_chats(chat_id, msg_id)
        if section == "addpet": return start_add_pet(chat_id, msg_id)
        if section == "sim": return show_sim(chat_id, msg_id)
        if section == "kaggle": return show_kaggle(chat_id, msg_id)
        if section == "auth": return show_auth(chat_id, msg_id)
        if section == "reset": return show_reset(chat_id, msg_id)
        if section == "health": return show_health(chat_id, msg_id)
        return show_menu(chat_id, msg_id)
    if p == "regrole" or p.startswith("wiz:"):
        pass  # keep wizard / registration state
    else:
        s["await"] = None

    # --- catalog filters ---
    if p == "cf":
        f = s["cat"]
        action = parts[1]
        if action == "species": f["species"] = cycle_value(["all", "dog", "cat"], f["species"]); f["page"] = 0
        elif action == "health": f["health_status"] = cycle_value(["all", "healthy", "minor_needs", "special_needs"], f["health_status"]); f["page"] = 0
        elif action == "age": f["age_group"] = cycle_value(["all", "young", "adult", "senior"], f["age_group"]); f["page"] = 0
        elif action == "sort": f["sort"] = cycle_value(["risk_desc", "days_desc", "age_asc", "raised_asc"], f["sort"])
        elif action == "prev": f["page"] = max(0, f["page"] - 1)
        elif action == "next": f["page"] += 1
        elif action == "reset": s["cat"] = {"species": "all", "health_status": "all", "age_group": "all", "city": "all", "q": "", "sort": "risk_desc", "page": 0}
        elif action == "q":
            s["await"] = {"kind": "cat_q"}
            return ui(chat_id, msg_id, "🔎 Введи текст для поиска по имени/породе/описанию (или /cancel):", kb([[btn("❌ Отмена", "cf:noop"), btn("🏠 Меню", "menu")]]))
        return show_catalog(chat_id, msg_id)

    # --- pet card / edit / delete ---
    if p == "pet":
        return show_pet(chat_id, msg_id, parts[1])
    if p == "edit":
        return show_edit_menu(chat_id, msg_id, parts[1])
    if p == "ef":
        field, pet_id = parts[1], parts[2]
        if field == "health":
            return do_edit_health(chat_id, msg_id, pet_id)
        s["await"] = {"kind": "pet_edit", "pet_id": pet_id, "field": field}
        hint = {"name": "новое имя (1–60 симв.)", "breed": "новую породу", "age": "возраст в месяцах (1–240)",
                "city": "город", "desc": "новое описание (мин. 5 симв.)"}.get(field, "значение")
        return ui(chat_id, msg_id, f"✏️ Введи {hint} для <code>{esc(pet_id)}</code>:", kb([[btn("❌ Отмена", f"edit:{pet_id}"), btn("🏠 Меню", "menu")]]))
    if p == "del":
        pet_id = parts[1]
        return ui(chat_id, msg_id, f"🗑 Удалить питомца <code>{esc(pet_id)}</code>? (DELETE /api/pets/{esc(pet_id)})",
                  kb([[btn("✅ Да, удалить", f"delok:{pet_id}")], [btn("← Отмена", f"pet:{pet_id}"), btn("🏠 Меню", "menu")]]))
    if p == "delok":
        pet_id = parts[1]
        data, status = api(s, "DELETE", f"/api/pets/{pet_id}")
        if status != 200:
            return ui(chat_id, msg_id, "❌ " + api_err(data, status), kb([[btn("← К карточке", f"pet:{pet_id}"), btn("🏠 Меню", "menu")]]))
        return ui(chat_id, msg_id, f"✅ Питомец удалён: status={data.get('status')} · pet_id={esc(data.get('pet_id'))}",
                  kb([[btn("🐾 Каталог", "m:catalog"), btn("🏠 Меню", "menu")]]))

    # --- recommendations / swipes ---
    if p == "rec":
        action = parts[1]
        if action == "next":
            if s.get("rec"):
                s["rec_idx"] += 1
            return render_feed(chat_id, msg_id)
        if action == "reload":
            return open_feed(chat_id, msg_id)
        if action == "settings":
            return show_rec_settings(chat_id, msg_id)
        if action == "set":
            what = parts[2]
            if what == "mode": s["mode"] = "baseline" if s["mode"] == "fair" else "fair"
            elif what == "alpha": s["alpha"] = cycle_value(ALPHA_CYCLE, s["alpha"])
            elif what == "beta": s["beta"] = cycle_value(BETA_CYCLE, s["beta"])
            return show_rec_settings(chat_id, msg_id)
    if p == "sw":
        return handle_swipe(chat_id, msg_id, parts[1], parts[2])

    # --- profile ---
    if p == "pf":
        field = parts[1]
        if field == "bio":
            s["await"] = {"kind": "profile_bio"}
            return ui(chat_id, msg_id, "✏️ Введи новое био анкеты (текст):", kb([[btn("❌ Отмена", "m:profile"), btn("🏠 Меню", "menu")]]))
        cur = api(s, "GET", f"/api/profile/{s['user_id']}")[0].get(field)
        return update_profile_field(chat_id, msg_id, field, cycle_value(PROFILE_CYCLES[field], cur))

    # --- donations & expenses ---
    if p == "donate":
        pet_id = parts[1]
        pet_name = None
        pdata, pst = api(s, "GET", f"/api/pets/{pet_id}")
        if pst == 200:
            pet_name = (pdata.get("pet") or {}).get("name")
        return show_donate_start(chat_id, msg_id, pet_id=pet_id, pet_name=pet_name)
    if p == "dn":
        action = parts[1]
        d = s["don"] or {"pet_id": None, "pet_name": "Общий фонд приюта", "category": None}
        s["don"] = d
        if action == "fund":
            d["pet_id"] = None
            d["pet_name"] = "Общий фонд приюта"
            return show_donate_categories(chat_id, msg_id)
        if action == "cat":
            d["category"] = parts[2]
            return show_donate_amounts(chat_id, msg_id)
        if action == "amt":
            return submit_donation(chat_id, msg_id, parts[2])
        if action == "custom":
            s["await"] = {"kind": "donate_amount"}
            return ui(chat_id, msg_id, "✏️ Введи сумму пожертвования в BYN (например 15):", kb([[btn("❌ Отмена", "m:donate"), btn("🏠 Меню", "menu")]]))
    if p == "ex":
        action = parts[1]
        e = s["exp"] or {}
        s["exp"] = e
        if action == "cat":
            e["category"] = parts[2]
            return show_expense_amounts(chat_id, msg_id)
        if action == "amt":
            e["amount"] = float(parts[2])
            s["await"] = {"kind": "expense_title"}
            return ui(chat_id, msg_id, "🧾 Введи описание расхода (например «Корм для приюта», мин. 3 симв.):", kb([[btn("❌ Отмена", "m:expense"), btn("🏠 Меню", "menu")]]))
        if action == "custom":
            s["await"] = {"kind": "expense_amount"}
            return ui(chat_id, msg_id, "✏️ Введи сумму расхода в BYN:", kb([[btn("❌ Отмена", "m:expense"), btn("🏠 Меню", "menu")]]))

    # --- owner cabinet / applications / chats ---
    if p == "own":
        s["owner_filter"] = parts[2]
        return show_owner(chat_id, msg_id)
    if p == "app":
        return show_app(chat_id, msg_id, parts[1])
    if p == "dec":
        return decide_app(chat_id, msg_id, parts[2], parts[1])
    if p == "decf":
        decision, app_id = parts[1], parts[2]
        s["await"] = {"kind": "decision_feedback", "app_id": app_id, "decision": decision}
        return ui(chat_id, msg_id, f"✏️ Введи комментарий для решения <b>{esc(decision)}</b> по <code>{esc(app_id)}</code>:",
                  kb([[btn("← К заявке", f"app:{app_id}"), btn("🏠 Меню", "menu")]]))
    if p == "msgtest":
        app_id = parts[1]
        data, status = api(s, "POST", f"/api/chats/{app_id}/messages", payload={"sender": "adopter", "text": "Проверка защиты чата от QA-бота"})
        if status == 200:
            text = f"⚠️ Чат доступен (заявка matched): сообщение отправлено\n{esc(json.dumps(data, ensure_ascii=False)[:500])}"
        else:
            text = f"🧪 POST /api/chats/{esc(app_id)}/messages → {api_err(data, status)}"
        return ui(chat_id, msg_id, text, kb([[btn("← К заявке", f"app:{app_id}"), btn("🏠 Меню", "menu")]]))
    if p == "chat":
        return show_chat(chat_id, msg_id, parts[1])
    if p == "chatmsg":
        sender, app_id = parts[1], parts[2]
        s["chat_sender"] = sender
        s["await"] = {"kind": "chat_msg", "app_id": app_id, "sender": sender}
        return ui(chat_id, msg_id, f"💬 Введи текст сообщения (как <b>{esc(sender)}</b>) для заявки <code>{esc(app_id)}</code>:",
                  kb([[btn("← К чату", f"chat:{app_id}"), btn("🏠 Меню", "menu")]]))

    # --- add pet wizard ---
    if p == "wiz":
        action = parts[1]
        if action == "cancel":
            s["wiz"] = None
            return show_menu(chat_id, msg_id)
        if action == "species" and s.get("wiz"):
            return wiz_after_species(chat_id, msg_id, parts[2])
        if action == "publish":
            return wiz_publish(chat_id, msg_id)

    # --- simulation ---
    if p == "sim":
        action = parts[1]
        sim = s["sim"]
        if action in ("n", "s", "a", "b"):
            key = {"n": "n_users", "s": "swipes", "a": "alpha", "b": "beta"}[action]
            sim[key] = cycle_value(SIM_CYCLES[key][1], sim[key])
            return show_sim(chat_id, msg_id)
        if action == "run":
            return run_sim(chat_id, msg_id)

    # --- kaggle ---
    if p == "kag":
        if parts[1] == "charts":
            return send_kaggle_charts(chat_id, msg_id)

    # --- auth ---
    if p == "au":
        action = parts[1]
        if action == "login": return do_login(chat_id, msg_id, parts[2])
        if action == "me": return do_me(chat_id, msg_id)
        if action == "logout": return do_logout(chat_id, msg_id)
        if action == "reg":
            s["await"] = {"kind": "reg_name"}
            return ui(chat_id, msg_id, "📝 Регистрация (POST /api/auth/register)\nШаг 1/4 — введи имя (мин. 2 символа):", kb([[btn("❌ Отмена", "m:auth"), btn("🏠 Меню", "menu")]]))
    if p == "regrole":
        aw = s.get("await") or {}
        role = parts[1]
        payload = {"name": aw.get("name"), "email": aw.get("email"), "password": aw.get("password"), "role": role}
        s["await"] = None
        data, status = api(s, "POST", "/api/auth/register", payload=payload, with_token=False)
        if status != 200:
            return ui(chat_id, msg_id, "❌ Регистрация: " + api_err(data, status), kb([[btn("← Назад", "m:auth")]]))
        s["auth_token"] = data.get("token")
        s["auth_user"] = data.get("user")
        s["user_id"] = (data.get("user") or {}).get("id") or s["user_id"]
        tg("sendMessage", chat_id=chat_id, text="✅ Регистрация успешна, токен сохранён.", parse_mode="HTML")
        return show_auth(chat_id, msg_id)

    # --- reset ---
    if p == "reset":
        return do_reset(chat_id, msg_id)
    return show_menu(chat_id, msg_id)


# ---------------- Text message router ----------------

def handle_await_text(chat_id: int, msg_id, text: str):
    s = sess(chat_id)
    aw = s["await"]
    kind = aw["kind"]

    if kind == "cat_q":
        s["await"] = None
        s["cat"]["q"] = text if text != "-" else ""
        s["cat"]["page"] = 0
        return show_catalog(chat_id, msg_id)

    if kind == "pet_edit":
        s["await"] = None
        field, pet_id = aw["field"], aw["pet_id"]
        payload = {}
        if field == "name":
            if not (1 <= len(text) <= 60):
                return send(chat_id, "❌ Имя должно быть 1–60 символов. Попробуй ещё раз.", kb([[btn("✏️ Заново", f"ef:name:{pet_id}"), btn("🏠 Меню", "menu")]]))
            payload["name"] = text
        elif field == "breed":
            payload["breed"] = text
        elif field == "age":
            if not text.isdigit() or not (1 <= int(text) <= 240):
                return send(chat_id, "❌ Возраст — целое число 1–240. Попробуй ещё раз.", kb([[btn("✏️ Заново", f"ef:age:{pet_id}"), btn("🏠 Меню", "menu")]]))
            payload["age_months"] = int(text)
        elif field == "city":
            payload["city"] = text
        elif field == "desc":
            if len(text) < 5:
                return send(chat_id, "❌ Описание — минимум 5 символов.", kb([[btn("✏️ Заново", f"ef:desc:{pet_id}"), btn("🏠 Меню", "menu")]]))
            payload["description"] = text
        data, status = api(s, "PUT", f"/api/pets/{pet_id}", payload=payload)
        if status != 200:
            return send(chat_id, "❌ " + api_err(data, status), kb([[btn("← К карточке", f"pet:{pet_id}"), btn("🏠 Меню", "menu")]]))
        send(chat_id, f"✅ Обновлено: {esc(payload)}", kb([[btn("📄 Карточка", f"pet:{pet_id}"), btn("✏️ Ещё править", f"edit:{pet_id}")]]))
        return None

    if kind == "profile_bio":
        s["await"] = None
        return update_profile_field(chat_id, msg_id, "bio", text)

    if kind == "donate_amount":
        s["await"] = None
        try:
            amount = float(text.replace(",", "."))
        except ValueError:
            return send(chat_id, "❌ Введи число, например 15.", kb([[btn("✏️ Своя сумма", "dn:custom"), btn("🏠 Меню", "menu")]]))
        if amount <= 0 or amount > 100000:
            return send(chat_id, "❌ Сумма должна быть от 0.01 до 100 000 BYN.", kb([[btn("✏️ Своя сумма", "dn:custom"), btn("🏠 Меню", "menu")]]))
        return submit_donation(chat_id, msg_id, amount)

    if kind == "expense_amount":
        s["await"] = None
        try:
            amount = float(text.replace(",", "."))
        except ValueError:
            return send(chat_id, "❌ Введи число, например 15.", kb([[btn("✏️ Своя сумма", "ex:custom"), btn("🏠 Меню", "menu")]]))
        if amount <= 0 or amount > 100000:
            return send(chat_id, "❌ Сумма должна быть от 0.01 до 100 000 BYN.", kb([[btn("✏️ Своя сумма", "ex:custom"), btn("🏠 Меню", "menu")]]))
        s["exp"]["amount"] = amount
        s["await"] = {"kind": "expense_title"}
        return send(chat_id, "🧾 Теперь введи описание расхода (мин. 3 символа):", kb([[btn("❌ Отмена", "m:expense"), btn("🏠 Меню", "menu")]]))

    if kind == "expense_title":
        s["await"] = None
        if len(text) < 3:
            s["await"] = {"kind": "expense_title"}
            return send(chat_id, "❌ Описание — минимум 3 символа. Попробуй ещё раз:", kb([[btn("❌ Отмена", "m:expense"), btn("🏠 Меню", "menu")]]))
        return submit_expense(chat_id, msg_id, text)

    if kind == "decision_feedback":
        s["await"] = None
        return decide_app(chat_id, msg_id, aw["app_id"], aw["decision"], text)

    if kind == "chat_msg":
        s["await"] = None
        data, status = api(s, "POST", f"/api/chats/{aw['app_id']}/messages", payload={"sender": aw["sender"], "text": text[:1000]})
        if status != 200:
            return send(chat_id, "❌ " + api_err(data, status), kb([[btn("← К заявке", f"app:{aw['app_id']}"), btn("🏠 Меню", "menu")]]))
        send(chat_id, f"✅ Сообщение отправлено ({esc(data.get('sender_name'))}): {esc(data.get('text'))}", kb([[btn("← К чату", f"chat:{aw['app_id']}")]]))
        return None

    if kind == "reg_name":
        if len(text) < 2:
            return send(chat_id, "❌ Имя — минимум 2 символа. Введи снова:", kb([[btn("❌ Отмена", "m:auth")]]))
        aw["name"] = text
        aw["kind"] = "reg_email"
        return send(chat_id, "📝 Шаг 2/4 — введи email:", kb([[btn("❌ Отмена", "m:auth")]]))

    if kind == "reg_email":
        if "@" not in text:
            return send(chat_id, "❌ Некорректный email. Введи снова:", kb([[btn("❌ Отмена", "m:auth")]]))
        aw["email"] = text
        aw["kind"] = "reg_password"
        return send(chat_id, "📝 Шаг 3/4 — придумай пароль (мин. 4 символа):", kb([[btn("❌ Отмена", "m:auth")]]))

    if kind == "reg_password":
        if len(text) < 4:
            return send(chat_id, "❌ Пароль — минимум 4 символа. Введи снова:", kb([[btn("❌ Отмена", "m:auth")]]))
        aw["password"] = text
        return send(chat_id, "📝 Шаг 4/4 — выбери роль:", kb([[btn("👤 Пользователь", "regrole:user"), btn("🏠 Приют", "regrole:shelter"), btn("🛡 Админ", "regrole:admin")], [btn("❌ Отмена", "m:auth")]]))

    s["await"] = None
    return send(chat_id, "Не понял ввод. Открой /menu.", kb([[btn("🏠 Меню", "menu")]]))


def handle_wizard_text(chat_id: int, msg_id, text: str):
    s = sess(chat_id)
    w = s["wiz"]
    step = w.get("step")

    if step == "name":
        if not (1 <= len(text) <= 60):
            return send(chat_id, "❌ Кличка — 1–60 символов. Введи снова:", wiz_cancel_kb())
        w["name"] = text
        return wiz_species_prompt(chat_id, s)

    if step == "age":
        if not text.isdigit() or not (1 <= int(text) <= 240):
            return send(chat_id, "❌ Возраст — целое число от 1 до 240 месяцев. Введи снова:", wiz_cancel_kb())
        w["age_months"] = int(text)
        w["step"] = "breed"
        return send(chat_id, f"🐾 <b>{esc(w['name'])}</b> · возраст {w['age_months']} мес.\nВведи породу (или «-» для «Метис»):", wiz_cancel_kb())

    if step == "breed":
        w["breed"] = "Метис" if text.strip() in ("-", "") else text.strip()
        w["step"] = "description"
        return send(chat_id, f"🐾 <b>{esc(w['name'])}</b> · {esc(w['breed'])}.\nВведи описание (минимум 10 символов):", wiz_cancel_kb())

    if step == "description":
        if len(text) < 10:
            return send(chat_id, "❌ Описание — минимум 10 символов. Введи снова:", wiz_cancel_kb())
        w["description"] = text
        return wiz_assist(chat_id, msg_id)

    return None


HELP_TEXT = (
    "🧪 <b>QA-бот «Дай Лапу»</b>\n"
    "Позволяет проверить все функции приложения из Telegram.\n\n"
    "Команды:\n"
    "/start, /menu — главное меню разделов\n"
    "/cancel — отменить текущий ввод/мастер\n"
    "/id — показать chat_id\n"
    "/help — эта справка\n\n"
    "Все кнопки меню вызывают реальный API (DayLapu.Api) и показывают ответы, статусы и ошибки."
)


def handle_text(chat_id: int, msg: dict):
    s = sess(chat_id)
    text = (msg.get("text") or "").strip()
    msg_id = msg.get("message_id")
    if not text:
        return send(chat_id, "Поддерживаются текстовые сообщения и кнопки. /menu", kb([[btn("🏠 Меню", "menu")]]))
    if text.startswith("/"):
        cmd = text.split()[0].split("@")[0].lower()
        if cmd in ("/start", "/menu"):
            clear_transient(s)
            return show_menu(chat_id)
        if cmd == "/cancel":
            clear_transient(s)
            send(chat_id, "Отменено.")
            return show_menu(chat_id)
        if cmd == "/id":
            return send(chat_id, f"chat_id: <code>{chat_id}</code>")
        if cmd == "/help":
            return send(chat_id, HELP_TEXT, kb([[btn("🏠 Меню", "menu")]]))
        return send(chat_id, "Неизвестная команда. /help", kb([[btn("🏠 Меню", "menu")]]))
    if s.get("wiz"):
        return handle_wizard_text(chat_id, msg_id, text)
    if s.get("await"):
        return handle_await_text(chat_id, None, text)
    return send(chat_id, "Выбери раздел в меню /menu.", kb([[btn("🏠 Меню", "menu")]]))


# ---------------- Polling loop ----------------

def handle_update(update: dict) -> None:
    if "callback_query" in update:
        cq = update["callback_query"]
        msg = cq.get("message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        if chat_id is None:
            return
        handle_callback(chat_id, msg.get("message_id"), cq.get("data") or "", cq.get("id"))
        return
    if "message" in update:
        msg = update["message"]
        chat = msg.get("chat") or {}
        if chat.get("type") != "private":
            return
        handle_text(chat["id"], msg)


def run() -> None:
    me = tg("getMe")
    if not me.get("ok"):
        print("ERROR: Telegram API:", me.get("description"), file=sys.stderr)
        sys.exit(1)
    username = (me.get("result") or {}).get("username")
    print(f"QA-бот запущен: @{username} → API {API_BASE}", flush=True)
    tg("deleteWebhook")
    offset = 0
    while True:
        try:
            data = tg("getUpdates", offset=offset, timeout=25, allowed_updates=["message", "callback_query"])
            if not data.get("ok"):
                print("[poll] getUpdates:", data.get("description"), file=sys.stderr)
                time.sleep(3)
                continue
            for update in data.get("result") or []:
                offset = update["update_id"] + 1
                try:
                    handle_update(update)
                except Exception as exc:  # keep bot alive on handler errors
                    print(f"[handler] update {update.get('update_id')}: {exc}", file=sys.stderr)
        except KeyboardInterrupt:
            break
        except Exception as exc:
            print("[poll]", exc, file=sys.stderr)
            time.sleep(2)


if __name__ == "__main__":
    run()



