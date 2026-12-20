# Tech Context — «Дай Лапу»

## Актуальный стек
- **Backend:** ASP.NET Core Minimal API, `TargetFramework net10.0`, C# с `Nullable` и `ImplicitUsings`.
- **Пакет:** `Microsoft.Data.Sqlite` 11.0.1 (единственная NuGet-зависимость).
- **БД:** SQLite, файл `data/daylapu.db` (создаётся при старте; в `.gitignore`).
- **Frontend:** чистые HTML/CSS/JS, без npm-сборки и без внешних CDN; фото в `app/static/photos/pet_01.jpg … pet_36.jpg`.
- **Проверенный тулчейн:** .NET SDK `10.0.301`, macOS; запуск из корня репозитория.

## Команды
```bash
# Проверить SDK
dotnet --version

# Сборка
dotnet build DayLapu.Api/DayLapu.Api.csproj

# Запуск (из корня репозитория)
dotnet run --project DayLapu.Api/DayLapu.Api.csproj --urls http://127.0.0.1:8000
```
- Приложение: `http://127.0.0.1:8000`
- Health-check: `GET http://127.0.0.1:8000/api/health`
- Для телефона в той же Wi-Fi сети: `--urls http://0.0.0.0:8000`, открыть `http://<IP-компьютера>:8000`.
- Остановка: `Ctrl+C`.
- Сброс демо: остановить сервер, удалить `data/daylapu.db` (и `-shm`/`-wal`, если есть), запустить снова.

## Окружение и ограничения
- На «чистом» окружении нужен .NET SDK 10.0; первая сборка восстанавливает `Microsoft.Data.Sqlite` 11.0.1 с nuget.org (или из локального кэша).
- Node.js, Docker, PostgreSQL, внешние API и платёжные шлюзы не требуются.
- Python-зависимости из `requirements.txt` (FastAPI, scikit-learn, LightGBM, CatBoost и др.) относятся только к раннему прототипу/ноутбуку и не нужны для запуска актуального .NET-приложения.
- Локальная расшифровка аудио выполнялась скиллом tsukiko (`/Applications/tsukiko.app/Contents/Helpers/tsukiko-transcribe`, модель `ggml-large-v3-turbo`); к рантайму проекта отношения не имеет.

## Конфигурация
- `DayLapu.Api/appsettings.json` — только логирование и `AllowedHosts: "*"`.
- `DayLapu.Api/Properties/launchSettings.json` — профили IDE; при запуске с `--urls http://127.0.0.1:8000` используется явный адрес.
