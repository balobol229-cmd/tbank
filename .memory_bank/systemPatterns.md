# System Patterns — «Дай Лапу»

## Архитектура (фактическая, по коду)
```
Браузер (desktop/mobile)
  └─ app/static/index.html + app.js + styles.css + photos/   (vanilla HTML/CSS/JS, без CDN и сборки)
        │  fetch, JSON snake_case
        ▼
DayLapu.Api/Program.cs  — ASP.NET Core Minimal API (.NET 10)
  ├─ Services/DatabaseService.cs   — SQLite data/daylapu.db, параметризованный SQL, автосев из data/seed_pets.json
  ├─ Services/AdoptionRiskModel.cs — оценка риска долгого ожидания (калибровка по Kaggle-аудиту)
  ├─ Services/FairPetRecommender.cs — профиль, рекомендации Fair-AI/CTR, свайпы, заявки, чаты, питомцы
  └─ Services/AbSimulator.cs       — A/B-симуляция Baseline CTR vs Fair-AI
        │
        ▼
artifacts/ (feature_schema.json, ab_simulation_summary.json, catboost_training.json, risk_model_bundle.joblib, charts/*.png)
```

## Принятые решения
- `JsonNamingPolicy.SnakeCaseLower` для всех JSON; фронтенд ожидает snake_case.
- Один процесс обслуживает и API, и статику (`/static`), и графики (`/artifacts-charts`); отдельный веб-сервер/Docker не нужен.
- SQLite вместо in-memory: данные переживают перезапуск сервера (проверено).
- Глобальный middleware ошибок: `422` валидация, `404` не найдено, `403` запрещено, `409` конфликт, `500` без стектрейсов.
- Автономный фронтенд без внешних шрифтов, иконок и CDN — работает офлайн.
- Пароли пользователей хранятся как PBKDF2-хэши (SHA-256, соль, 10000 итераций); сырых секретов/токенов в коде нет.

## Схема БД (SQLite, `data/daylapu.db`)
- `pets` — питомцы (имя, вид, порода, возраст в месяцах, пол, размер, окрас, тёмный окрас, здоровье, особые нужды, прививки/стерилизация/дети/животные/квартира, энергия, часы одиночества, нужный опыт, дней в приюте, город, приют, контакт куратора, описание, фото, галерея, палитра).
- `users` — пользователи (id, name, email, password_hash, role: `user`/`shelter`/`admin`, created_at).
- `user_profiles` — анкета усыновителя (JSON).
- `swipes` — действия лайк/дизлайк/помощь.
- `applications` — заявки-отклики и их статусы (pending/matched/rejected и др.), данные анкеты.
- `donations` — пожертвования (питомец или общий фонд, донор, сумма, валюта, категория, комментарий, дата).
- `expenses` — расходы (категория, название, сумма, чек/акт, дата).

Схема создаётся и мигрирует автоматически при старте (`CREATE TABLE IF NOT EXISTS`, безопасная миграция `gallery_urls`). Если таблица `pets` пуста — сеются 36 питомцев из `data/seed_pets.json`; если пуста `users` — 3 демо-аккаунта; также сеются стартовые пожертвования и расходы.

## Границы модулей
- `DayLapu.Api/**` — только бэкенд и API-контракт.
- `app/static/**` — только фронтенд; общается с бэком через `/api/*`.
- `data/seed_pets.json` — входные seed-данные; `data/daylapu.db` — runtime-артефакт, в git игнорируется.
- `artifacts/**` — артефакты ML-модели и графики (часть читается бэкендом при старте).
- `app/*.py`, `app/ml/**`, `requirements.txt`, `tests/test_api_and_db.py` — ранний Python/FastAPI-прототип; актуальный рантайм его не использует.
- `Инфа/**` — исходные материалы хакатона и расшифровки; не участвует в рантайме.

## Важные архитектурные нюансы (для честного отчёта)
- ADR-003 упоминает 6 таблиц, фактически в `DatabaseService` их 7 (добавлена `users`).
- Токены входа хранятся в `ConcurrentDictionary` в памяти процесса: после перезапуска сервера старый токен недействителен.
- Проверка токена/роли реализована только для `/api/auth/me`; изменяющие эндпоинты (`POST/PUT/DELETE /api/pets`, `POST /api/charity/expenses`) не требуют авторизации — демо-режим.
- Оплата пожертвований не вызывает платёжный шлюз (симуляция).
