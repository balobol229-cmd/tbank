from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import Database
from app.main import app
from app.ml.recommender import FairPetRecommender
from app.schemas import NewPetCreate


def test_db_persistence_for_pets_and_charity(tmp_path: Path) -> None:
    db_file = tmp_path / "test_daylapu.db"
    db = Database(db_file)

    # 1. Seeded pets and charity records exist
    pets = db.load_pets()
    assert len(pets) >= 20
    summary_before = db.get_charity_summary()
    assert summary_before["total_donated"] > 0
    assert summary_before["total_spent"] > 0

    # 2. Add a pet via FairPetRecommender backed by DB and verify reload
    rec1 = FairPetRecommender(db=db)
    created = rec1.add_pet(
        NewPetCreate(
            name="Тестовый Бим",
            species="dog",
            age_months=48,
            description="Спокойный пёс для проверки сохранения в SQLite базе данных.",
        )
    )
    assert created.name == "Тестовый Бим"

    # 3. Record donation and expense in DB
    db.add_donation(
        pet_id=created.id,
        pet_name=created.name,
        donor_name="Жюри Тест",
        amount=75.0,
        category="Корм",
        comment="На корм",
    )
    db.add_expense(
        pet_id=created.id,
        pet_name=created.name,
        category="Корм",
        title="Покупка корма для Бим",
        amount=40.0,
        receipt_note="Чек №999",
    )

    # 4. Reload from same DB file and verify persistence
    db2 = Database(db_file)
    rec2 = FairPetRecommender(db=db2)
    assert created.id in rec2.pets_by_id
    summary_after = db2.get_charity_summary()
    assert summary_after["total_donated"] == round(summary_before["total_donated"] + 75.0, 2)
    assert summary_after["total_spent"] == round(summary_before["total_spent"] + 40.0, 2)


def test_api_mvp_scenarios_and_validation() -> None:
    async def _run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Health & DB check
            health = await client.get("/api/health")
            assert health.status_code == 200
            assert health.json()["db_connected"] is True

            # 2. Catalog scenario
            cat_resp = await client.get("/api/catalog?species=dog")
            assert cat_resp.status_code == 200
            cat_data = cat_resp.json()
            assert cat_data["total"] > 0
            assert all(item["pet"]["species"] == "dog" for item in cat_data["items"])

            # 3. Charity summary ("Итоги и отчёт")
            sum_resp = await client.get("/api/charity/summary")
            assert sum_resp.status_code == 200
            sum_data = sum_resp.json()
            assert "total_donated" in sum_data
            assert "total_spent" in sum_data
            assert "balance" in sum_data
            assert "platform_totals" in sum_data

            # 4. Validation: negative donation must return clean 422 without stack trace
            bad_don = await client.post(
                "/api/donations",
                json={"amount": -50, "category": "Корм", "donor_name": "Тест"},
            )
            assert bad_don.status_code == 422
            bad_json = bad_don.json()
            assert bad_json["error"] == "validation_error"
            assert "traceback" not in str(bad_json).lower()

            # 5. Not found pet in donation returns clean 404
            missing_don = await client.post(
                "/api/donations",
                json={"pet_id": "non_existent_pet", "amount": 20, "category": "Корм", "donor_name": "Тест"},
            )
            assert missing_don.status_code == 404
            assert missing_don.json()["error"] == "http_error"

    asyncio.run(_run())
