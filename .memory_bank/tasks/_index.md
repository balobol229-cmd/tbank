# Task Registry — «Дай Лапу»

| ID | Task | Owner / Role | Status | Priority | Notes |
|---|---|---|---|---|---|
| 001 | Cross-platform README + requirements/bonus mapping | Orchestrator (docs) | [Completed] | P0 | Done 2026-12-20: `README.md` updated; verified build + smoke + restart persistence |
| 002 | Optional auth hardening for mutating endpoints | Backend coder / QA | [To Do] (optional, after demo dry run) | P2 | Not required for MVP; do not start before mandatory dry run |

## Mandatory code tasks
None. Mandatory four functions are already present in the repository and build succeeds. Remaining mandatory work is manual demo verification and the 7-minute defense — see `PLAN.md`.

## Backlog candidates (not scheduled)
- Telegram-бот (бонус, не реализован; не заявлять как готовый).
- Реальный платёжный шлюз, S3-хранилище, верификация чеков.
- Уборка/выделение раннего Python-прототипа (`app/*.py`) — только после защиты, чтобы не ломать тесты и статику.
