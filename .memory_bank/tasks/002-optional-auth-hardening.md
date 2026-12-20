# Task Card 002 — Optional Auth Hardening for Mutating Endpoints

Priority: P2 (optional, post-demo). Status: To Do. Do not start unless the user explicitly wants security hardening after the mandatory clean-run demo.

## Scope & Assigned Worktree
- Repository: current repo; create an isolated branch/worktree before editing.
- Goal: enforce bearer-token authentication and role checks on mutating endpoints without breaking existing demo flows, registration/login, or tests.

## File Boundaries
- Allowed: `DayLapu.Api/Program.cs`, `DayLapu.Api/Services/DatabaseService.cs` (only if needed), `DayLapu.Api/Models/Schemas.cs`, `tests/test_dotnet_e2e.py`, `tests/test_api_and_db.py` (only related assertions), `README.md` (only demo-account/auth limitation wording).
- Forbidden: `app/static/**` unless a frontend change is strictly required and approved; `.agents/**` (Red Zone); `Инфа/**`; `data/**`.

## Frozen Contract
- Existing endpoints keep paths, JSON `snake_case` shapes and status codes.
- `POST /api/auth/login` / `POST /api/auth/register` continue returning `{ status, token, user }`.
- Mutating routes (`POST/PUT/DELETE /api/pets...`, `POST /api/charity/expenses`, `PUT /api/pets/{petId}`, `DELETE /api/pets/{petId}`) require `Authorization: Bearer <token>` issued to roles `shelter` or `admin`; unauthorized/forbidden responses use existing clean error JSON (`401`/`403`), no stack traces.
- Frontend demo flows that call these routes from `app/static/app.js` must continue working when logged in as a demo shelter/admin account; otherwise explicitly report the required frontend delta before coding.

## Implementation Guidelines
- Reuse `authTokens` or introduce a small token-role lookup; no hardcoded secrets.
- Keep error handling consistent with the global middleware; log no passwords/tokens.
- Add focused API tests for 401 (no token), 403 (role `user`), and 200 (shelter/admin).

## Acceptance Criteria
- `dotnet build DayLapu.Api/DayLapu.Api.csproj` succeeds with 0 errors.
- Tests prove unauthorized users cannot edit/delete pets or add expenses; authorized shelter/admin can.
- Existing mandatory flow (catalog, add pet, donate, summary, restart persistence) still passes.
- README limitations updated to reflect the new auth behavior; QA verdict PASS required before merge.
