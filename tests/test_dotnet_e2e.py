from __future__ import annotations

import shutil
import socket
import subprocess
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
DOTNET_DLL = ROOT / "DayLapu.Api" / "bin" / "Debug" / "net10.0" / "DayLapu.Api.dll"


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_ready(base_url: str, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    last_err: Exception | None = None
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/api/health", timeout=1.5)
            if r.status_code == 200:
                return
        except Exception as exc:
            last_err = exc
        time.sleep(0.25)
    raise RuntimeError(f".NET server did not start in {timeout}s: {last_err}")


def _login_headers(
    client: httpx.Client,
    email: str = "admin@daylapu.by",
    password: str = "demo123",
) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def _prepare_isolated_root(tmp_path: Path) -> Path:
    # Copy minimal static & seed data into isolated content root
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "data" / "seed_pets.json", tmp_path / "data" / "seed_pets.json")

    static_dst = tmp_path / "app" / "static"
    static_dst.mkdir(parents=True, exist_ok=True)
    for fname in ("index.html", "app.js", "styles.css"):
        shutil.copy2(ROOT / "app" / "static" / fname, static_dst / fname)
    photos_dst = static_dst / "photos"
    photos_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "app" / "static" / "photos" / "pet_01.jpg", photos_dst / "pet_01.jpg")

    artifacts_dst = tmp_path / "artifacts"
    artifacts_dst.mkdir(parents=True, exist_ok=True)
    for fname in ("feature_schema.json", "ab_simulation_summary.json"):
        src = ROOT / "artifacts" / fname
        if src.exists():
            shutil.copy2(src, artifacts_dst / fname)

    return tmp_path


class DotNetServerHandle:
    def __init__(self, content_root: Path):
        self.content_root = content_root
        self.port = _find_free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.proc: subprocess.Popen | None = None

    def start(self) -> None:
        assert DOTNET_DLL.exists(), f"Compiled .NET DLL not found: {DOTNET_DLL}"
        self.proc = subprocess.Popen(
            [
                "dotnet",
                "exec",
                str(DOTNET_DLL),
                "--urls",
                self.base_url,
                "--contentRoot",
                str(self.content_root),
            ],
            cwd=str(ROOT),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _wait_ready(self.base_url)

    def stop(self) -> None:
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None

    def restart(self) -> None:
        self.stop()
        time.sleep(0.3)
        self.start()


@pytest.fixture()
def dotnet_server(tmp_path: Path):
    iso_root = _prepare_isolated_root(tmp_path)
    handle = DotNetServerHandle(iso_root)
    handle.start()
    try:
        yield handle
    finally:
        handle.stop()


def test_e2e_jury_core_flow_and_server_restart_persistence(dotnet_server: DotNetServerHandle) -> None:
    """Главный сценарий жюри: каталог -> добавить питомца -> пожертвовать -> отчёт -> перезапуск сервера."""
    with httpx.Client(base_url=dotnet_server.base_url, timeout=10.0) as c:
        # 1. Frontend & Static assets
        idx = c.get("/")
        assert idx.status_code == 200
        assert "fullscreen-swiper" in idx.text
        assert "tab-catalog" in idx.text
        assert "tab-charity" in idx.text
        assert "donate-modal" in idx.text
        assert c.get("/static/app.js").status_code == 200
        assert c.get("/static/styles.css").status_code == 200
        assert c.get("/static/photos/pet_01.jpg").status_code == 200

        # 2. Health & initial catalog
        health = c.get("/api/health").json()
        assert health["status"] == "ok"
        assert health["db_connected"] is True
        assert "ASP.NET" in health["backend"]
        initial_pets = health["pets_count"]
        assert initial_pets >= 36

        cat_dogs = c.get("/api/catalog", params={"species": "dog"}).json()
        assert cat_dogs["total"] > 0
        assert all(item["pet"]["species"] == "dog" for item in cat_dogs["items"])

        cat_special = c.get("/api/catalog", params={"health_status": "special_needs"}).json()
        assert cat_special["total"] > 0
        assert all(item["pet"]["health_status"] == "special_needs" for item in cat_special["items"])

        admin_headers = _login_headers(c)
        summary_before = c.get("/api/charity/summary", headers=admin_headers).json()
        assert summary_before["scope"] == "owner"
        donated_before = summary_before["total_donated"]
        spent_before = summary_before["total_spent"]

        # 3. ML Assistant + Add new pet
        assist = c.post(
            "/api/pets/assist",
            json={"name": "Дружок", "species": "dog", "age_months": 84, "health_status": "special_needs"},
        ).json()
        assert 0.5 <= assist["risk_score"] <= 1.0
        assert len(assist["generated_description"]) >= 20

        created_pet = c.post(
            "/api/pets",
            json={
                "name": "Дружок-Тест",
                "species": "dog",
                "breed": "Метис",
                "age_months": 84,
                "size": "medium",
                "health_status": "special_needs",
                "special_needs_note": "Спокойный, любит неспешные прогулки",
                "description": "Добрый взрослый пёс, проверен тестом на сохранение в SQLite.",
            },
        )
        assert created_pet.status_code == 200
        pet_id = created_pet.json()["id"]

        # Verify pet appears in catalog search
        found = c.get("/api/catalog", params={"q": "Дружок-Тест"}).json()
        assert found["total"] == 1
        assert found["items"][0]["pet"]["id"] == pet_id

        # 4. Donate to new pet + general fund, add transparent expense
        d1 = c.post(
            "/api/donations",
            json={
                "pet_id": pet_id,
                "donor_name": "Член Жюри",
                "amount": 55.5,
                "category": "Лечение",
                "comment": "На осмотр ветеринара",
            },
        )
        assert d1.status_code == 200
        assert d1.json()["donation"]["amount"] == 55.5

        d2 = c.post(
            "/api/donations",
            json={
                "donor_name": "Волонтёр",
                "amount": 44.5,
                "category": "Корм",
                "comment": "В общий фонд",
            },
        )
        assert d2.status_code == 200

        e1 = c.post(
            "/api/charity/expenses",
            headers=admin_headers,
            json={
                "pet_id": pet_id,
                "category": "Лечение",
                "title": "Приём ветеринара и витамины для Дружка",
                "amount": 32.0,
                "receipt_note": "Чек №777",
            },
        )
        assert e1.status_code == 200

        summary_mid = c.get("/api/charity/summary", headers=admin_headers).json()
        assert summary_mid["total_donated"] == round(donated_before + 100.0, 2)
        assert summary_mid["total_spent"] == round(spent_before + 32.0, 2)
        assert summary_mid["balance"] == round(summary_mid["total_donated"] - summary_mid["total_spent"], 2)

    # 5. HARD SERVER RESTART — verify SQLite persistence!
    dotnet_server.restart()

    with httpx.Client(base_url=dotnet_server.base_url, timeout=10.0) as c:
        health_after = c.get("/api/health").json()
        assert health_after["pets_count"] == initial_pets + 1

        found_after = c.get("/api/catalog", params={"q": "Дружок-Тест"}).json()
        assert found_after["total"] == 1
        assert found_after["items"][0]["donations_raised"] == 55.5

        admin_headers = _login_headers(c)
        summary_after = c.get("/api/charity/summary", headers=admin_headers).json()
        assert summary_after["total_donated"] == round(donated_before + 100.0, 2)
        assert summary_after["total_spent"] == round(spent_before + 32.0, 2)
        assert any(d["donor_name"] == "Член Жюри" for d in summary_after["recent_donations"])
        assert any(e["receipt_note"] == "Чек №777" for e in summary_after["recent_expenses"])


def test_e2e_swiper_profile_owner_chat_and_ml_simulation(dotnet_server: DotNetServerHandle) -> None:
    """Свайпер (Fair-AI vs CTR), профиль, кабинет хозяина, чат только после мэтча, портрет и A/B симуляция."""
    uid = "e2e_adopter"
    with httpx.Client(base_url=dotnet_server.base_url, timeout=10.0) as c:
        # Profile update
        prof_resp = c.put(
            f"/api/profile/{uid}",
            json={
                "user_id": uid,
                "city": "Минск",
                "preferred_species": "any",
                "housing": "apartment",
                "has_kids": False,
                "has_other_pets": False,
                "hours_away": 8,
                "activity_level": 2,
                "experience_level": 2,
                "openness": 0.85,
                "bio": "Спокойная квартира, готов помочь взрослому питомцу.",
            },
        )
        assert prof_resp.status_code == 200
        assert c.get(f"/api/profile/{uid}").json()["openness"] == 0.85

        # Recommendations in both modes
        fair = c.get("/api/recommendations", params={"user_id": uid, "mode": "fair", "alpha": 0.4}).json()
        base = c.get("/api/recommendations", params={"user_id": uid, "mode": "baseline"}).json()
        assert len(fair["items"]) >= 3
        assert len(base["items"]) >= 3

        pet1 = fair["items"][0]["pet"]["id"]
        pet2 = fair["items"][1]["pet"]["id"]
        pet3 = fair["items"][2]["pet"]["id"]

        # Swipes: like, help, dislike
        s_like = c.post("/api/swipe", json={"user_id": uid, "pet_id": pet1, "action": "like"}).json()
        app_id = s_like["application_id"]
        assert app_id is not None and s_like["application_status"] == "pending"

        s_help = c.post("/api/swipe", json={"user_id": uid, "pet_id": pet2, "action": "help"}).json()
        assert s_help["status"] == "ok"

        s_dis = c.post("/api/swipe", json={"user_id": uid, "pet_id": pet3, "action": "dislike"}).json()
        assert s_dis["status"] == "ok"

        # Chat must be forbidden BEFORE owner approval
        chat_blocked = c.post(f"/api/chats/{app_id}/messages", json={"sender": "adopter", "text": "Привет"})
        assert chat_blocked.status_code == 403

        # Owner approves application -> chat unlocks
        apps = c.get("/api/applications", params={"user_id": uid, "status": "pending"}).json()
        assert apps["pending_count"] >= 1

        approved = c.post(
            f"/api/applications/{app_id}/decision",
            json={"decision": "approve", "feedback": "Отличная анкета!"},
        ).json()
        assert approved["status"] == "matched"
        assert len(approved["messages"]) == 1

        msg = c.post(
            f"/api/chats/{app_id}/messages",
            json={"sender": "adopter", "text": "Спасибо! Могу приехать завтра."},
        ).json()
        assert msg["text"] == "Спасибо! Могу приехать завтра."

        chats = c.get(f"/api/chats/{uid}").json()
        assert len(chats["items"]) == 1
        assert len(chats["items"][0]["messages"]) == 2

        # Taste portrait
        portrait = c.get(f"/api/taste-portrait/{uid}").json()
        assert portrait["swipes_count"] == 3
        assert len(portrait["top_matches"]) == 3

        # A/B Simulation & Kaggle report
        sim = c.post("/api/simulate", json={"n_users": 200, "swipes_per_user": 7, "alpha": 0.35}).json()
        assert sim["fair_ai"]["exposure_gini"] < sim["baseline"]["exposure_gini"]
        assert len(sim["pareto_curve"]) == 5

        kaggle = c.get("/api/kaggle-report").json()
        assert "metrics" in kaggle

        # Session reset
        reset = c.post("/api/session/reset", params={"user_id": uid}).json()
        assert reset["status"] == "reset"


def test_e2e_validation_and_clean_error_responses(dotnet_server: DotNetServerHandle) -> None:
    """Проверка валидации (422) и 404 без утечки сырых ошибок/стектрейсов."""
    with httpx.Client(base_url=dotnet_server.base_url, timeout=10.0) as c:
        # Negative donation
        r1 = c.post("/api/donations", json={"amount": -25, "category": "Корм", "donor_name": "Тест"})
        assert r1.status_code == 422
        assert r1.json()["error"] == "validation_error"
        assert "exception" not in r1.text.lower()

        # Invalid donation category
        r2 = c.post("/api/donations", json={"amount": 25, "category": "Неизвестно", "donor_name": "Тест"})
        assert r2.status_code == 422

        # Non-existent pet donation
        r3 = c.post("/api/donations", json={"pet_id": "missing_pet", "amount": 20, "category": "Корм"})
        assert r3.status_code == 404
        assert r3.json()["error"] == "http_error"

        # Invalid pet creation (empty name & short description)
        r4 = c.post("/api/pets", json={"name": "", "species": "dog", "age_months": 12, "description": "коротко"})
        assert r4.status_code == 422

        # Invalid expense (admin is allowed to reach validation)
        admin_headers = _login_headers(c)
        r5 = c.post(
            "/api/charity/expenses",
            headers=admin_headers,
            json={"category": "Корм", "title": "ab", "amount": 0},
        )
        assert r5.status_code == 422

        # Non-existent application decision
        r6 = c.post("/api/applications/app_missing/decision", json={"decision": "approve"})
        assert r6.status_code == 404


def test_e2e_auth_three_demo_roles_gallery_and_admin_crud(dotnet_server: DotNetServerHandle) -> None:
    """Проверка 3 тестовых ролей (приют/админ/пользователь), регистрации, галереи, карточки питомца и CRUD."""
    with httpx.Client(base_url=dotnet_server.base_url, timeout=10.0) as c:
        # 1. Login all 3 seeded demo accounts
        role_headers: dict[str, dict[str, str]] = {}
        for email, expected_role in (
            ("shelter@daylapu.by", "shelter"),
            ("admin@daylapu.by", "admin"),
            ("user@daylapu.by", "user"),
        ):
            r = c.post("/api/auth/login", json={"email": email, "password": "demo123"})
            assert r.status_code == 200
            body = r.json()
            assert body["user"]["role"] == expected_role
            assert body["token"].startswith("dl_")
            headers = {"Authorization": f"Bearer {body['token']}"}
            role_headers[expected_role] = headers
            me = c.get("/api/auth/me", headers=headers)
            assert me.status_code == 200
            assert me.json()["user"]["email"] == email

        # 1b. Role-based dashboard scoping
        guest_summary = c.get("/api/charity/summary").json()
        assert guest_summary["scope"] == "public"
        assert guest_summary["viewer"]["role"] == "guest"
        assert guest_summary["total_spent"] == 0
        assert guest_summary["recent_expenses"] == []
        assert all(cat["spent"] == 0 for cat in guest_summary["by_category"])

        user_summary = c.get("/api/charity/summary", headers=role_headers["user"]).json()
        assert user_summary["scope"] == "public"
        assert user_summary["viewer"]["role"] == "user"
        assert user_summary["viewer"]["id"] == "usr_user"
        assert user_summary["recent_expenses"] == []

        owner_summary = c.get("/api/charity/summary", headers=role_headers["shelter"]).json()
        assert owner_summary["scope"] == "owner"
        assert owner_summary["total_spent"] > 0
        assert len(owner_summary["recent_expenses"]) > 0

        # User cannot add a shelter expense, guest has no personal dashboard
        forbidden = c.post(
            "/api/charity/expenses",
            headers=role_headers["user"],
            json={"category": "Корм", "title": "Попытка пользователя", "amount": 10},
        )
        assert forbidden.status_code == 403
        assert c.get("/api/charity/me").status_code == 401

        # Personal donation attribution + /api/charity/me for Anna
        user_donation = c.post(
            "/api/donations",
            headers=role_headers["user"],
            json={"donor_name": "Анна", "amount": 15.0, "category": "Корм", "comment": "От Анны"},
        )
        assert user_donation.status_code == 200
        assert user_donation.json()["donation"]["user_id"] == "usr_user"
        me_charity = c.get("/api/charity/me", headers=role_headers["user"]).json()
        assert me_charity["donations_count"] >= 1
        assert me_charity["total_donated"] >= 15.0

        # 1c. Dynamic expense categories ("статьи"): defaults + staff-only creation
        default_cats = c.get("/api/charity/categories").json()["items"]
        assert {"Корм", "Лечение", "Передержка", "Стерилизация"}.issubset(set(default_cats))

        user_cat = c.post(
            "/api/charity/categories",
            headers=role_headers["user"],
            json={"name": "Транспорт"},
        )
        assert user_cat.status_code == 403

        new_cat = c.post(
            "/api/charity/categories",
            headers=role_headers["admin"],
            json={"name": "Медикаменты", "target_amount": 500.0},
        )
        assert new_cat.status_code == 200
        assert new_cat.json()["category"] == "Медикаменты"
        assert new_cat.json()["target_amount"] == 500.0
        assert c.get("/api/charity/categories").json()["targets"]["Медикаменты"] == 500.0
        assert "Медикаменты" in c.get("/api/charity/categories").json()["items"]

        no_goal_cat = c.post(
            "/api/charity/categories",
            headers=role_headers["shelter"],
            json={"name": "Транспорт"},
        )
        assert no_goal_cat.status_code == 422

        dup_cat = c.post(
            "/api/charity/categories",
            headers=role_headers["shelter"],
            json={"name": "медикаменты", "target_amount": 100.0},
        )
        assert dup_cat.status_code == 409

        cat_expense = c.post(
            "/api/charity/expenses",
            headers=role_headers["admin"],
            json={"category": "Медикаменты", "title": "Закупка препаратов", "amount": 21.0},
        )
        assert cat_expense.status_code == 200
        admin_summary = c.get("/api/charity/summary", headers=role_headers["admin"]).json()
        assert any(
            cat["category"] == "Медикаменты"
            and cat["spent"] == 21.0
            and cat["target_amount"] == 500.0
            for cat in admin_summary["by_category"]
        )

        # 2. Register a new account + wrong password rejection
        reg = c.post(
            "/api/auth/register",
            json={"name": "Новый Волонтёр", "email": "newvol@daylapu.by", "password": "secret123", "role": "shelter"},
        )
        assert reg.status_code == 200
        assert reg.json()["user"]["role"] == "shelter"

        bad_login = c.post("/api/auth/login", json={"email": "newvol@daylapu.by", "password": "wrong"})
        assert bad_login.status_code == 401

        # 3. Pet detail card + gallery + city filter + analytics timeline
        cat = c.get("/api/catalog", params={"city": "Минск"}).json()
        assert cat["total"] > 0
        sample_id = cat["items"][0]["pet"]["id"]
        detail = c.get(f"/api/pets/{sample_id}").json()
        assert detail["pet"]["id"] == sample_id
        assert len(detail["pet"]["gallery_urls"]) >= 2

        summary = c.get("/api/charity/summary", headers=role_headers["admin"]).json()
        assert len(summary["timeline"]) >= 1

        # 4. Shelter Admin CRUD: create -> edit -> delete -> verify after restart
        created = c.post(
            "/api/pets",
            json={
                "name": "Круди",
                "species": "cat",
                "age_months": 24,
                "description": "Кот для проверки редактирования и удаления в админке приюта.",
                "gallery_urls": ["/static/photos/pet_01.jpg", "/static/photos/pet_02.jpg"],
            },
        ).json()
        pid = created["id"]
        assert len(created["gallery_urls"]) == 2

        upd = c.put(f"/api/pets/{pid}", json={"name": "Круди-Обновлён", "city": "Гродно"})
        assert upd.status_code == 200
        assert upd.json()["pet"]["name"] == "Круди-Обновлён"
        assert upd.json()["pet"]["city"] == "Гродно"

        deleted = c.delete(f"/api/pets/{pid}")
        assert deleted.status_code == 200
        assert c.get(f"/api/pets/{pid}").status_code == 404

    # Verify registered user & deletion persisted after server restart
    dotnet_server.restart()
    with httpx.Client(base_url=dotnet_server.base_url, timeout=10.0) as c:
        r_again = c.post("/api/auth/login", json={"email": "newvol@daylapu.by", "password": "secret123"})
        assert r_again.status_code == 200
        assert c.get(f"/api/pets/{pid}").status_code == 404
