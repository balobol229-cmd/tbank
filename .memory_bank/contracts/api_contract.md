# Frozen API Contract — DayLapu.Api (.NET 10)

Status: **Frozen / as-built** (verified against `DayLapu.Api/Program.cs` and runtime smoke test 2026-12-20).
Naming: JSON `snake_case`. Errors: `{ "error": "...", "detail": "..." }` with 422 validation, 404 not found, 403 forbidden, 409 conflict, 500 internal.

## Mandatory MVP endpoints

### `GET /api/catalog`
Query: `species` (`all|cat|dog`), `health_status` (`all|healthy|minor_needs|special_needs`), `age_group` (`all|young|adult|senior`; young <=12 mo, adult 13..59, senior >=60), `city` (`all|<city>`), `q` (search across name/breed/color/city/description), `sort` (`risk_desc|days_desc|age_asc|raised_asc`).
Response: `{ "total": number, "items": [{ "pet": Pet, "risk_score": number, "is_vulnerable": bool, "donations_raised": number, "donation_goal": number, ... }] }`.

### `POST /api/pets`
Body `NewPetCreate`: `name` (1..60), `species` (`cat|dog`), `age_months` (1..240), `description` (>=10 chars); optional `breed`, `size`, `gender`, `color`, `is_dark_coat`, `health_status`, `special_needs_note`, `vaccinated`, `sterilized`, `kids_ok`, `other_pets_ok`, `apartment_ok`, `energy_level`, `alone_hours_max`, `experience_needed`, `days_in_shelter`, `photo_count`, `city`, `shelter_name`, `curator_contact`, `image_url`, `gallery_urls`.
Response: **created `Pet` object directly** (not wrapped in `{pet: ...}`), HTTP 200. Persisted in SQLite `pets`; appears in `/api/catalog` and recommendations.

### `GET /api/pets/{petId}`
Response: `{ "pet": Pet, "risk_score": number, "is_vulnerable": bool, "risk_factors": [...], "donations_raised": number, "donation_goal": number }`. 404 if missing.

### `POST /api/donations`
Body `DonationCreate`: `pet_id` (nullable; null/empty = general shelter fund), `donor_name` (empty => "Анонимный друг"), `amount` (>0 and <=100000 BYN), `category` in `{ "Корм", "Лечение", "Передержка", "Стерилизация" }`, `comment`.
Response: `{ "status": "ok", "donation": DonationItem, "charity_summary": CharitySummary }`. Simulated payment only; persisted in `donations`; increments pet helps when `pet_id` set.

### `GET /api/charity/summary`
Response `CharitySummary`: `currency`, `total_donated`, `total_spent`, `balance`, `donations_count`, `expenses_count`, `by_category`, `recent_donations`, `recent_expenses`, `timeline`, `platform_totals`. Aggregates computed from SQLite (`SUM` over `donations` / `expenses`).

### `POST /api/charity/expenses`
Body `ExpenseCreate`: `category` in allowed set, `title` (>=3 chars), `amount` (>0, <=100000), `pet_id` optional, `receipt_note` optional.
Response: `{ "status": "ok", "expense": ExpenseItem, "charity_summary": CharitySummary }`.

## Bonus / supporting endpoints
- `GET /api/health` — `{ status, backend, db_connected, pets_count, risk_model_source, is_kaggle_ensemble, kaggle_metrics }`.
- `GET /api/kaggle-report` — Kaggle metrics, A/B summary, chart URLs under `/artifacts-charts/...`.
- `POST /api/auth/register` — `{ name (>=2), email (contains @), password (>=4), role }` => `{ status, token, user }`.
- `POST /api/auth/login` — `{ email, password }` => `{ status, token, user }` or 401.
- `GET /api/auth/me` — `Authorization: Bearer <token>` => `{ status, user }` or 401.
- `GET /api/profile/{userId}`, `PUT /api/profile/{userId}` — adopter profile (`UserProfile`); validation: `hours_away` 0..12, `activity_level` 1..5.
- `GET /api/recommendations?user_id=&mode=fair|baseline&alpha=&beta=&limit=` — ranked feed with ML scores.
- `POST /api/swipe` — `{ user_id, pet_id, action: "like"|"dislike"|"help", ... }`.
- `POST /api/session/reset?user_id=demo_user` — reset demo session.
- `GET /api/pets` — `{ items: [...] }` catalog with risk (used by admin list).
- `PUT /api/pets/{petId}` — edit pet; `DELETE /api/pets/{petId}` — delete pet (admin CRUD).
- `POST /api/pets/assist` — ML risk forecast and description assistance for new pet form.
- `POST /api/simulate` — A/B simulation `{ n_users (50..1000), swipes_per_user (5..30), alpha, beta }`.
- `GET /api/matches/{userId}`, `GET /api/taste-portrait/{userId}`.
- `GET /api/applications?user_id=&status=` — owner inbox; `POST /api/applications/{applicationId}/decision` — `{ decision: "approve"|"reject", feedback }`.
- `GET /api/chats/{userId}`; `POST /api/chats/{applicationId}/messages` — `{ sender, text (1..1000) }`; returns 403 unless application is matched.

## Persistence invariant
All pets, donations, expenses, profiles, swipes, applications, chats and users live in SQLite `data/daylapu.db`; data survives page reload and server restart. DB auto-seeds 36 pets, 3 demo users, starter donations and expenses on first run.
