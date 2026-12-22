# 🐾 Дай Лапу — Fair-AI платформа пристройства животных и прозрачной благотворительности

> **Коротко о решении:** Веб-платформа на **ASP.NET Core (.NET 10) + SQLite** с мобильным полноэкранным свайпером, прозрачным финансовым отчётом сборов/расходов, админкой приюта, авторизацией по ролям и Telegram-ботом. В рекомендациях вместо жадного CTR-ранжирования работает **3-слойный Fair-AI реранкер («Второй шанс»)** поверх модели риска долгого ожидания (**5-fold LightGBM + CatBoost**, `ROC-AUC = 0.7865` на реальных `14 993` анкетах PetFinder.my), который на офлайн A/B-симуляции снизил неравенство показов (`Exposure Gini`) с `0.856` до **`0.553`** и поднял покрытие каталога с `21.0%` до **`73.8%`**.

## Оглавление

1. [Скриншоты приложения (Telegram Mini App)](#скриншоты-приложения-telegram-mini-app)
2. [В чём суть задачи](#в-чём-суть-задачи)
3. [Архитектура и сквозной сценарий](#архитектура-и-сквозной-сценарий)
4. [ML-модели и Fair-AI ранжирование](#ml-модели-и-fair-ai-ранжирование)
5. [Результаты обучения и A/B-симуляции (Kaggle PetFinder)](#результаты-обучения-и-ab-симуляции-kaggle-petfinder)
6. [Реализованный функционал (MVP и бонусы)](#реализованный-функционал-mvp-и-бонусы)
7. [Проверка качества и тесты](#проверка-качества-и-тесты)
8. [Структура репозитория](#структура-репозитория)
9. [Инструкция по запуску](#инструкция-по-запуску)
10. [Честные ограничения MVP и планы развития](#честные-ограничения-mvp-и-планы-развития)

---

## Скриншоты приложения (Telegram Mini App)

<table>
  <tr>
    <td width="25%" align="center">
      <b>Главная (Mini App)</b><br/><br/>
      <img src="artifacts/screenshots/01_mini_home.png" alt="Главная Telegram Mini App Дай Лапу" width="100%"/>
    </td>
    <td width="25%" align="center">
      <b>Fair-AI свайпер</b><br/><br/>
      <img src="artifacts/screenshots/02_mini_swiper.png" alt="Fair-AI свайпер в Telegram Mini App" width="100%"/>
    </td>
    <td width="25%" align="center">
      <b>Каталог и фильтры</b><br/><br/>
      <img src="artifacts/screenshots/03_mini_catalog.png" alt="Каталог питомцев в Telegram Mini App" width="100%"/>
    </td>
    <td width="25%" align="center">
      <b>Кабинет приюта (ML)</b><br/><br/>
      <img src="artifacts/screenshots/04_mini_cabinet.png" alt="Кабинет приюта с ML-совместимостью" width="100%"/>
    </td>
  </tr>
</table>

---

## В чём суть задачи

У приютов для животных две системные проблемы, которые не решаются обычным «каталогом объявлений»:

1. **Перекос внимания в обычных лентах (Popularity Bias).** В классических лентах по кликам (`Baseline CTR`) щенки, котята и «фотогеничные» животные забирают до 80% показов, а взрослые животные, питомцы с тёмным окрасом и особенностями здоровья «застревают» на дне выдачи на месяцы.
2. **Недоверие к благотворительным сборам.** Пользователи готовы помогать даже без усыновления, но хотят видеть не просто кнопку «Перевести», а честный баланс: **сколько собрано, сколько потрачено, на какие категории и по каким документам/чекам**.
3. **Импульсивные отклики и возвраты.** Без проверки условий жизни (квартира/дом, дети, другие животные, часы отсутствия) и двустороннего подтверждения куратором растёт нагрузка на волонтёров и риск возврата животного.

---

## Архитектура и сквозной сценарий

Активный бэкенд — **ASP.NET Core Minimal API (.NET 10)** с встроенной БД **SQLite** (`Microsoft.Data.Sqlite`), раздающий единым процессом REST API (`snake_case` JSON), автономный мобильный SPA-фронтенд без внешних CDN (`app/static/`) и графики ML-аудита (`artifacts/charts/`).

```mermaid
flowchart LR
    U["Пользователь / Телефон<br/>Свайпы 100dvh · Каталог · Отчёт"] --> API["ASP.NET Core (.NET 10)<br/>DayLapu.Api · порт 8000"]
    TG["Telegram-бот<br/>telegram_bot.py"] --> API
    CF["Cloudflare Tunnel<br/>cloudflared · HTTPS"] --> API

    API --> DB[("SQLite<br/>data/daylapu.db<br/>6 таблиц + автосид")]
    API --> REC["FairPetRecommender<br/>Hard Filters · TF-IDF · Rocchio · UCB"]
    REC --> RISK["AdoptionRiskModel<br/>Underdog Risk Score"]
    API --> SIM["AbSimulator<br/>Baseline CTR vs Fair-AI"]
```

### Главный сквозной сценарий (проверка жюри)

1. **Полноэкранный свайпер (`📱 Свайпы`)** открывается сразу на телефоне; по кнопке `← Назад` доступен **Каталог** с поиском, фильтрами (`вид`, `здоровье`, `возраст`, `город`) и прогрессом сборов.
2. **Карточка питомца** открывается по клику на любую анкету в каталоге: галерея фото, приют, контакт куратора, все параметры ухода и кнопка **«🏠 Забрать в семью»**.
3. **Добавление питомца (`Отдать питомца`)** с ML-помощником текста сохраняет анкету в SQLite (`POST /api/pets`).
4. **Пожертвование (`💝 Помочь`)** на конкретного питомца или общий фонд сохраняется в SQLite (`POST /api/donations`) и мгновенно обновляет прогресс-бар и общий сбор.
5. **Честный отчёт (`Итоги и отчёт`)** считает баланс «собрано − потрачено» агрегацией по БД (`GET /api/charity/summary`), показывает чеки расходов и SVG-графики динамики сборов.
6. **Сохранность данных:** после перезагрузки страницы и полного перезапуска сервера все питомцы, пожертвования, расходы, аккаунты и заявки остаются в `data/daylapu.db`.

*(Подробнее об архитектурных решениях — в [`ADR.md`](ADR.md).)*

---

## ML-модели и Fair-AI ранжирование

### 1. Офлайн-модель риска долгого ожидания (Kaggle PetFinder.my)

Ноутбук [`notebooks/train_pet_adoption_fair_recsys_kaggle.ipynb`](notebooks/train_pet_adoption_fair_recsys_kaggle.ipynb) обучен на реальном датасете **PetFinder.my Adoption Prediction (`14 993` анкеты)**:

- **Признаки (`50` фич, схема — [`artifacts/feature_schema.json`](artifacts/feature_schema.json)):**
  - табличные признаки (`Age`, `age_log`, `is_baby`, `is_senior`, `Health`, `is_special_needs`, `is_dark_coat`, `MaturitySize`, `PhotoAmt`, `care_score`, `is_mixed_breed`, кросс-фичи `age_x_health`, `age_x_size`);
  - текстовые фичи: `16` SVD-компонент поверх текстовых эмбеддингов описаний (`txt_svd_0..15`).
- **Модели:** 5-фолдовый стратифицированный ансамбль **LightGBM + CatBoost** (`artifacts/risk_model_bundle.joblib`), предсказывающий вероятность долгого ожидания дома (`Underdog Risk Score`), плюс регрессор `AdoptionSpeed` (метрика QWK).

### 2. Онлайн-ранжирование в `.NET 10` (`DayLapu.Api/Services/`)

В активном `.NET`-сервере на каждый запрос ленты работает **3-слойный пайплайн** ([`FairPetRecommender.cs`](DayLapu.Api/Services/FairPetRecommender.cs)):

1. **Слой 1 — Жёсткие фильтры безопасности (Hard Constraints):** питомец никогда не попадёт в выдачу, если нарушены ограничения пользователя (квартира vs частный дом, маленькие дети, другие животные, город, предпочтительный вид).
2. **Слой 2 — Контентный матчинг и онлайн-адаптация (`Relevance`):**
   - совместимость по темпераменту, допустимым часам в одиночестве и опыту владельца;
   - **триграммный TF-IDF (косинусное сходство)** между текстом анкеты пользователя и описанием питомца;
   - **контрастивное онлайн-обучение (Rocchio / EMA):** после каждого свайпа вектор вкуса сдвигается в сторону лайков и отталкивается от дизлайков (`Online Δ`), а открытость пользователя (`Openness`) плавно адаптируется к его реальным реакциям.
3. **Слой 3 — Fair-AI реранкер («Второй шанс») и UCB Exploration:**
   $$\text{Score}(u, i) = \text{Relevance}(u, i) + 0.55 \cdot \alpha \cdot \text{Risk}(i) \cdot \text{Openness}(u) + \beta \cdot \text{UCB}(i)$$
   где:
   - $\text{UCB}(i) = \min\!\left(1,\; \sqrt{\frac{\ln(N_{\text{total}} + 2)}{n_i + 1}}\right)$ — бонус исследования для новых и малопоказанных анкет (затухает по мере набора показов);
   - $\text{Risk}(i)$ — риск долгого ожидания из калиброванной логит-модели [`AdoptionRiskModel.cs`](DayLapu.Api/Services/AdoptionRiskModel.cs);
   - поверх итогового скора действуют **слоты-квоты** для уязвимых животных, чтобы они гарантированно получали показы у пользователей с подходящим образом жизни.

**Честная оговорка по инференсу моделей (без приукрашивания):**
- Обученный `joblib`-ансамбль **LightGBM + CatBoost** напрямую вызывается в Python-версии ([`app/ml/risk_model.py`](app/ml/risk_model.py), фолбэк — `HistGradientBoostingClassifier`).
- В активном **`.NET 10`-бэкенде** для автономного запуска одной командой без Python-рантайма работает **калиброванная логит-аппроксимация** ([`AdoptionRiskModel.cs`](DayLapu.Api/Services/AdoptionRiskModel.cs)) по тем же факторам риска, выявленным на PetFinder, а реальные метрики и графики Kaggle-ансамбля подгружаются из `artifacts/`. В продакшене LightGBM/CatBoost экспортируются в **ONNX** и запускаются внутри `.NET` через `Microsoft.ML.OnnxRuntime`.

---

## Результаты обучения и A/B-симуляции (Kaggle PetFinder)

### Качество 5-fold ансамбля LightGBM + CatBoost (OOF на `14 993` анкетах)

| Модель / Метрика | Значение |
|---|--:|
| LightGBM (5-fold OOF `ROC-AUC`) | `0.7235` |
| CatBoost (5-fold OOF `ROC-AUC`) | `0.7241` |
| **Blend LightGBM + CatBoost (`ROC-AUC`)** | **`0.7276`** |
| **Blend (`PR-AUC`)** | **`0.7204`** |
| **Риск «не найдёт дом за 100+ дней» (`ROC-AUC`)** | **`0.7865`** |
| `Brier Score` / `LogLoss` | `0.2111` / `0.6106` |
| Регрессия `AdoptionSpeed` (`QWK`) | `0.4188` |

### Офлайн A/B-симуляция на PetFinder (`artifacts/ab_simulation_summary.json`, `α = 0.35`)

| Метрика | Baseline CTR | Fair-AI (`α = 0.35`) | Эффект |
|---|--:|--:|--:|
| **Exposure Gini** (неравенство показов, ↓ лучше) | `0.8563` | **`0.5532`** | **−35.4%** |
| **Catalog Coverage** (доля увиденных анкет, ↑ лучше) | `21.0%` | **`73.8%`** | **×3.5** |
| **Доля показов уязвимым питомцам** | `47.7%` | **`69.9%`** | **+22.2 п.п.** |
| **Мэтчи уязвимых питомцев** | `1 507` (`8.47`/питомца) | **`2 057`** (`11.56`/питомца) | **+36.5%** |
| Общий Like Rate (плата за справедливость) | `45.14%` | `40.35%` | −4.79 п.п. |

![A/B сравнение Baseline CTR vs Fair-AI на PetFinder](artifacts/charts/ab_fairness_comparison.png)

---

## Реализованный функционал (MVP и бонусы)

| Блок | Что реализовано | Основные эндпоинты |
|---|---|---|
| **MVP 1 · Каталог и добавление** | 36 питомцев с фото в SQLite, форма добавления с ML-помощником | `GET /api/catalog`, `POST /api/pets`, `POST /api/pets/assist` |
| **MVP 2 · Карточка питомца** | Полная информация, галерея фото, приют, кнопка **«Забрать в семью»** | `GET /api/pets/{id}`, `POST /api/swipe` |
| **MVP 3 · Пожертвование** | Пресеты + своя сумма, 4 категории, привязка к питомцу или фонду | `POST /api/donations` |
| **MVP 4 · Честный отчёт** | Собрано / потрачено / остаток из БД, чеки расходов, добавление расхода | `GET /api/charity/summary`, `POST /api/charity/expenses` |
| **Бонус 01 · Регистрация и вход** | SQLite `users` + PBKDF2-хэш пароля, **3 тестовых входа в 1 клик** | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| **Бонус 02 · Поиск и фильтры** | Поиск по тексту + фильтры: вид, здоровье, возраст, **город**, сортировка | `GET /api/catalog?...` |
| **Бонус 03 · Галерея фото** | Массив `gallery_urls` в БД, загрузка нескольких фото, миниатюры | `POST /api/pets`, `GET /api/pets/{id}` |
| **Бонус 04 · Telegram-бот и Mini App** | Бот с каталогом/усыновлением/донатами/алертами ([`telegram_bot.py`](telegram_bot.py)) + **Telegram Mini App** (`?mini=1`, [`mini_bot.py`](mini_bot.py)) с HMAC-SHA256 проверкой `initData`, выбором роли и **персональной лентой свайпов** для каждого Telegram-пользователя | `POST /api/auth/telegram`, [`TelegramLaunch.cs`](DayLapu.Api/Services/TelegramLaunch.cs) |
| **Бонус 05 · Админка приюта** | Редактирование и удаление питомцев + одобрение/отклонение заявок и чат | `PUT /api/pets/{id}`, `DELETE /api/pets/{id}`, `POST /api/applications/{id}/decision` |
| **Бонус 06 · Аналитика сборов** | Живые SVG-графики динамики сборов по дням и структуры расходов | `GET /api/charity/summary` (`timeline`, `by_category`) |
| **Бонус · Мобильный Fair-AI свайпер** | Полноэкранное окно `100dvh`, жесты пальцем, живая панель `⚙️ ML` рядом с карточкой, A/B-симулятор | `GET /api/recommendations`, `POST /api/simulate`, `GET /api/taste-portrait/{id}` |

### Демо-аккаунты (создаются в SQLite автоматически, доступны в 1 клик в окне «👤 Войти»)

| Роль | Email | Пароль |
|---|---|---|
| 🏠 **1. Приют / волонтёр** | `shelter@daylapu.by` | `demo123` |
| 🛡️ **2. Администратор** | `admin@daylapu.by` | `demo123` |
| 👤 **3. Пользователь** | `user@daylapu.by` | `demo123` |

---

## Проверка качества и тесты

Все сценарии покрыты автоматическими тестами (**`11 passed`** в `pytest -v`):

1. **[`tests/test_dotnet_e2e.py`](tests/test_dotnet_e2e.py)** (4 сквозных теста против скомпилированной `DayLapu.Api.dll` на изолированной SQLite-БД):
   - полный сценарий жюри (`каталог → добавить питомца → пожертвовать → расход → честный отчёт`) + **жёсткий перезапуск процесса `.NET`-сервера** и проверка сохранности данных;
   - свайпер (`Fair-AI` / `CTR`), блокировка чата до одобрения (`403`), одобрение заявки и переписка, портрет по свайпам, A/B-симуляция;
   - валидация (`422`) и `404` без утечки стектрейсов;
   - авторизация всеми 3 демо-ролями, регистрация нового пользователя, галерея и редактирование/удаление в админке приюта (с проверкой после рестарта).
2. **[`tests/test_recommender_accuracy.py`](tests/test_recommender_accuracy.py)** (6 тестов качества ML-алгоритма): жёсткие фильтры безопасности (0 нарушений), `HitRate@3 ≥ 0.83`, `Precision@5 ≥ 0.65`, `NDCG@5 ≥ 0.70`, `Risk AUC ≥ 0.85`, падение Gini ≥ 40%, покрытие ≥ 95%, затухание UCB.
3. **[`tests/test_api_and_db.py`](tests/test_api_and_db.py)** (2 теста слоя SQLite и контрактов валидации).

---

## Структура репозитория

```text
.
├── README.md                          # Описание решения, ML-метрики и запуск
├── ADR.md                             # Architecture Decision Records (8 решений)
├── docker-compose.yml                 # ASP.NET Core + Cloudflare Tunnel (HTTPS)
├── .env.example                       # Шаблон переменных окружения для Telegram-бота
├── telegram_bot.py                    # Telegram-бот (каталог, усыновление, донаты, новые животные)
├── mini_bot.py                        # Отдельный Telegram-бот запуска Mini App (?mini=1)
├── DayLapu.Api/                       # Активный бэкенд (ASP.NET Core .NET 10)
│   ├── DayLapu.Api.csproj
│   ├── Dockerfile
│   ├── Program.cs                     # Все REST API эндпоинты, валидация, статика
│   ├── Models/Schemas.cs              # Модели API (snake_case)
│   └── Services/
│       ├── DatabaseService.cs         # SQLite (6 таблиц, PBKDF2, параметризованный SQL)
│       ├── FairPetRecommender.cs      # 3-слойный Fair-AI реранкер + онлайн Rocchio + чаты
│       ├── AdoptionRiskModel.cs       # Расчёт Underdog Risk Score + объяснение факторов
│       ├── AbSimulator.cs             # A/B-симулятор Baseline CTR vs Fair-AI
│       └── TelegramLaunch.cs          # HMAC-SHA256 верификация Telegram Mini App initData
├── app/
│   ├── static/                        # Мобильный SPA (index.html, app.js, styles.css, 36 фото)
│   └── ml/                            # Python-прототип ML (для pytest-метрик и Kaggle joblib)
├── data/
│   └── seed_pets.json                 # Стартовый каталог из 36 питомцев (БД создаётся сама)
├── artifacts/                         # Обученный Kaggle-ансамбль, метрики и 4 PNG-графика
├── notebooks/                         # Kaggle-ноутбук обучения LightGBM + CatBoost
└── tests/                             # E2E-тесты .NET, тесты SQLite и качества ML
```

---

## Инструкция по запуску

### Вариант 1. Локальный запуск на `localhost:8000` через `.NET 10` (Windows / macOS / Linux)

**Требования:** [.NET SDK 10.0](https://dotnet.microsoft.com/) (проверка: `dotnet --version`).

```bash
git clone https://github.com/balobol229-cmd/tbank.git
cd tbank
dotnet run --project DayLapu.Api/DayLapu.Api.csproj --urls http://127.0.0.1:8000
```

Откройте в браузере **`http://127.0.0.1:8000`**.
База данных SQLite (`data/daylapu.db`) создаётся и заполняется стартовыми данными автоматически при первом запуске (36 питомцев, 3 демо-аккаунта, стартовые сборы и чеки расходов).

*Для проверки с телефона в одной Wi-Fi сети:*
```bash
dotnet run --project DayLapu.Api/DayLapu.Api.csproj --urls http://0.0.0.0:8000
```
и откройте с телефона `http://<IP-вашего-ноутбука>:8000`.

### Вариант 2. Запуск на `localhost:8000` в Docker Desktop (+ Cloudflare HTTPS-туннель)

Если .NET SDK не установлен, достаточно Docker Desktop:

```bash
docker compose up -d --build
```

- Сайт и API сразу доступны локально на **`http://127.0.0.1:8000`** (SQLite сохраняется в volume `daylapu_data` и переживает `docker compose restart`).
- Публичный HTTPS-адрес (`https://*.trycloudflare.com`) можно получить командой:
  - PowerShell: `Invoke-RestMethod http://127.0.0.1:2000/quicktunnel`
  - macOS/Linux: `curl http://127.0.0.1:2000/quicktunnel`

### Постоянный развёрнутый демо-стенд (HTTPS, автодеплой из `main`)

- **`https://daylapu.45.91.248.78.sslip.io:9443`** (обновляется автоматически через GitHub Actions при пуше в `main`).

### Вариант 3. Запуск Telegram-бота и Telegram Mini App (опционально)

Обычный бот работает поверх запущенного `.NET`-сервера (порт `8000`) через long-polling — публичный домен не обязателен:

```powershell
pip install httpx
Copy-Item .env.example .env
# Впишите TELEGRAM_BOT_TOKEN в .env (файл в .gitignore, в git не попадает)
python telegram_bot.py
```

Для запуска **Telegram Mini App** (`?mini=1` с выбором роли и персональной историей свайпов на каждого Telegram-пользователя) укажите в `.env` публичный HTTPS-адрес `WEBAPP_URL` (например, из Cloudflare Tunnel) и отдельный `MINI_BOT_TOKEN`, затем запустите:

```powershell
python mini_bot.py
```

Бэкенд `.NET` проверяет подпись `initData` через HMAC-SHA256 ([`TelegramLaunch.cs`](DayLapu.Api/Services/TelegramLaunch.cs), окно свежести 15 минут) с использованием переменной `MINI_BOT_TOKEN` (передаётся в `docker-compose.yml` или окружение).

### Запуск всех тестов

Сначала соберите `.NET`-библиотеку (её используют сквозные тесты), затем запустите `pytest`:

```bash
dotnet build DayLapu.Api/DayLapu.Api.csproj
pip install -r requirements.txt pytest httpx
pytest -v
```

---

## Честные ограничения MVP и планы развития

- **Оплата пожертвований:** выполняется в демо-режиме (реальные списания не производятся, запись фиксируется в SQLite и сразу пересчитывает отчёт).
- **Токены авторизации:** хранятся в памяти процесса `.NET` (аккаунты и пароли лежат в SQLite, но при перезапуске сервера нужно нажать «Войти» заново).
- **Фото новых питомцев:** сохраняются как Data URL в SQLite; для продакшена требуется вынос в S3/MinIO и генерация превью.
- **ML-инференс в `.NET`:** в текущей сборке работает калиброванная логит-аппроксимация; следующий шаг — экспорт 5-fold LightGBM + CatBoost в `ONNX` и прямой запуск через `Microsoft.ML.OnnxRuntime`, а также переобучение на реальных логах свайпов приютов.
