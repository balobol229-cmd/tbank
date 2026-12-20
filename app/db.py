from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.ml.data_seed import get_seed_pets
from app.schemas import ApplicationItem, Pet, UserProfile


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "daylapu.db"


class Database:
    """SQLite-хранилище для каталога питомцев, анкет, заявок, пожертвований и отчёта."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_initial_data()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS pets (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    species TEXT NOT NULL,
                    breed TEXT NOT NULL,
                    age_months INTEGER NOT NULL,
                    size TEXT NOT NULL,
                    gender TEXT NOT NULL,
                    color TEXT NOT NULL,
                    is_dark_coat INTEGER NOT NULL DEFAULT 0,
                    health_status TEXT NOT NULL DEFAULT 'healthy',
                    special_needs_note TEXT NOT NULL DEFAULT '',
                    vaccinated INTEGER NOT NULL DEFAULT 1,
                    sterilized INTEGER NOT NULL DEFAULT 1,
                    kids_ok INTEGER NOT NULL DEFAULT 1,
                    other_pets_ok INTEGER NOT NULL DEFAULT 1,
                    apartment_ok INTEGER NOT NULL DEFAULT 1,
                    energy_level INTEGER NOT NULL DEFAULT 3,
                    alone_hours_max INTEGER NOT NULL DEFAULT 8,
                    experience_needed INTEGER NOT NULL DEFAULT 1,
                    days_in_shelter INTEGER NOT NULL DEFAULT 14,
                    photo_count INTEGER NOT NULL DEFAULT 3,
                    city TEXT NOT NULL DEFAULT 'Минск',
                    shelter_name TEXT NOT NULL DEFAULT 'Приют «Доброе сердце»',
                    curator_contact TEXT NOT NULL DEFAULT '@daylapu_minsk',
                    description TEXT NOT NULL,
                    image_url TEXT,
                    avatar_palette TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user', created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS telegram_links (
                    telegram_id INTEGER PRIMARY KEY,
                    user_id TEXT NOT NULL UNIQUE REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS user_profiles (
                    user_id TEXT PRIMARY KEY,
                    data_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS swipes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    pet_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS applications (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    pet_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS donations (
                    id TEXT PRIMARY KEY,
                    pet_id TEXT,
                    pet_name TEXT NOT NULL,
                    donor_name TEXT NOT NULL,
                    user_id TEXT,
                    amount REAL NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'BYN',
                    category TEXT NOT NULL,
                    comment TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS expenses (
                    id TEXT PRIMARY KEY,
                    pet_id TEXT,
                    pet_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    amount REAL NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'BYN',
                    receipt_note TEXT NOT NULL DEFAULT '',
                    created_by TEXT,
                    spent_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS charity_categories (
                    name TEXT PRIMARY KEY,
                    target_amount REAL NOT NULL DEFAULT 0,
                    created_by TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
            # Additive migrations for existing DB files
            for table, column, definition in (
                ("donations", "user_id", "TEXT"),
                ("expenses", "created_by", "TEXT"),
                ("charity_categories", "target_amount", "REAL NOT NULL DEFAULT 0"),
            ):
                try:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                except sqlite3.OperationalError:
                    pass

    def _seed_initial_data(self) -> None:
        with self._connect() as conn:
            pet_count = conn.execute("SELECT COUNT(*) FROM pets").fetchone()[0]
            if pet_count == 0:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for pet in get_seed_pets():
                    self._insert_pet_conn(conn, pet, now)

            don_count = conn.execute("SELECT COUNT(*) FROM donations").fetchone()[0]
            if don_count == 0:
                seed_donations = [
                    ("don_001", "pet_03", "Грейс", "Анна К.", 85.0, "BYN", "Лечение", "На курс поддержки суставов для Грейс", "2026-12-16 14:20"),
                    ("don_002", "pet_07", "Тайсон", "Дмитрий М.", 50.0, "BYN", "Корм", "На гипоаллергенный корм", "2026-12-17 11:05"),
                    ("don_003", None, "Общий фонд приюта", "Елена В.", 120.0, "BYN", "Стерилизация", "На плановую стерилизацию и прививки", "2026-12-18 16:40"),
                    ("don_004", "pet_12", "Луна", "Игорь С.", 65.0, "BYN", "Передержка", "Спасибо за заботу о малышах и старичках!", "2026-12-19 10:15"),
                    ("don_005", None, "Общий фонд приюта", "Команда Т-Банк Хакатон", 150.0, "BYN", "Корм", "Запас сухого и влажного корма на зиму", "2026-12-19 18:30"),
                ]
                conn.executemany(
                    """
                    INSERT INTO donations (id, pet_id, pet_name, donor_name, amount, currency, category, comment, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    seed_donations,
                )

            cat_count = conn.execute("SELECT COUNT(*) FROM charity_categories").fetchone()[0]
            if cat_count == 0:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                conn.executemany(
                    "INSERT OR IGNORE INTO charity_categories (name, target_amount, created_by, created_at) VALUES (?, 0, NULL, ?)",
                    [(name, now) for name in ("Корм", "Лечение", "Передержка", "Стерилизация")],
                )

            exp_count = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
            if exp_count == 0:
                seed_expenses = [
                    ("exp_001", "pet_03", "Грейс", "Лечение", "Рентген, анализы и хондропротекторы (клиника «Доктор Вет»)", 78.0, "BYN", "Чек №4412 от 17.12.2026", "2026-12-17 16:10"),
                    ("exp_002", None, "Общий фонд приюта", "Корм", "Закупка 30 кг корма премиум-класса для собак и кошек", 142.0, "BYN", "Накладная №109-Б", "2026-12-18 12:30"),
                    ("exp_003", None, "Общий фонд приюта", "Стерилизация", "Вакцинация (6 доз) + 2 плановые стерилизации", 110.0, "BYN", "Акт ветклиники №88", "2026-12-19 09:45"),
                    ("exp_004", "pet_12", "Луна", "Передержка", "Оплата тёплого вольера и пелёнок за декабрь", 45.0, "BYN", "Расписка передержки №14", "2026-12-19 17:00"),
                ]
                conn.executemany(
                    """
                    INSERT INTO expenses (id, pet_id, pet_name, category, title, amount, currency, receipt_note, spent_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    seed_expenses,
                )

    @staticmethod
    def _insert_pet_conn(conn: sqlite3.Connection, pet: Pet, created_at: str) -> None:
        conn.execute(
            """
            INSERT INTO pets (
                id, name, species, breed, age_months, size, gender, color, is_dark_coat,
                health_status, special_needs_note, vaccinated, sterilized, kids_ok,
                other_pets_ok, apartment_ok, energy_level, alone_hours_max,
                experience_needed, days_in_shelter, photo_count, city, shelter_name,
                curator_contact, description, image_url, avatar_palette, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pet.id,
                pet.name,
                pet.species,
                pet.breed,
                pet.age_months,
                pet.size,
                pet.gender,
                pet.color,
                int(pet.is_dark_coat),
                pet.health_status,
                pet.special_needs_note,
                int(pet.vaccinated),
                int(pet.sterilized),
                int(pet.kids_ok),
                int(pet.other_pets_ok),
                int(pet.apartment_ok),
                pet.energy_level,
                pet.alone_hours_max,
                pet.experience_needed,
                pet.days_in_shelter,
                pet.photo_count,
                pet.city,
                pet.shelter_name,
                pet.curator_contact,
                pet.description,
                pet.image_url,
                json.dumps(pet.avatar_palette, ensure_ascii=False),
                created_at,
            ),
        )

    def load_pets(self) -> list[Pet]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM pets ORDER BY rowid ASC").fetchall()
        pets: list[Pet] = []
        for row in rows:
            pets.append(
                Pet(
                    id=row["id"],
                    name=row["name"],
                    species=row["species"],
                    breed=row["breed"],
                    age_months=row["age_months"],
                    size=row["size"],
                    gender=row["gender"],
                    color=row["color"],
                    is_dark_coat=bool(row["is_dark_coat"]),
                    health_status=row["health_status"],
                    special_needs_note=row["special_needs_note"],
                    vaccinated=bool(row["vaccinated"]),
                    sterilized=bool(row["sterilized"]),
                    kids_ok=bool(row["kids_ok"]),
                    other_pets_ok=bool(row["other_pets_ok"]),
                    apartment_ok=bool(row["apartment_ok"]),
                    energy_level=row["energy_level"],
                    alone_hours_max=row["alone_hours_max"],
                    experience_needed=row["experience_needed"],
                    days_in_shelter=row["days_in_shelter"],
                    photo_count=row["photo_count"],
                    city=row["city"],
                    shelter_name=row["shelter_name"],
                    curator_contact=row["curator_contact"],
                    description=row["description"],
                    image_url=row["image_url"],
                    avatar_palette=json.loads(row["avatar_palette"] or "{}"),
                )
            )
        return pets

    def save_pet(self, pet: Pet) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            self._insert_pet_conn(conn, pet, now)

    def save_profile(self, profile: UserProfile) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_profiles (user_id, data_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    data_json = excluded.data_json,
                    updated_at = excluded.updated_at
                """,
                (profile.user_id, profile.model_dump_json(), now),
            )

    def load_profiles(self) -> dict[str, UserProfile]:
        with self._connect() as conn:
            rows = conn.execute("SELECT user_id, data_json FROM user_profiles").fetchall()
        result: dict[str, UserProfile] = {}
        for row in rows:
            result[row["user_id"]] = UserProfile.model_validate_json(row["data_json"])
        return result

    def save_swipe(self, user_id: str, pet_id: str, action: str) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO swipes (user_id, pet_id, action, created_at) VALUES (?, ?, ?, ?)",
                (user_id, pet_id, action, now),
            )

    def load_swipes(self, user_id: str) -> list[tuple[str, str]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT pet_id, action FROM swipes WHERE user_id = ? ORDER BY id ASC",
                (user_id,),
            ).fetchall()
        return [(r["pet_id"], r["action"]) for r in rows]

    def clear_swipes(self, user_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM swipes WHERE user_id = ?", (user_id,))

    def save_application(self, app_item: ApplicationItem) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO applications (id, user_id, pet_id, status, data_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status = excluded.status,
                    data_json = excluded.data_json
                """,
                (
                    app_item.id,
                    app_item.user_id,
                    app_item.pet.id,
                    app_item.status,
                    app_item.model_dump_json(),
                    app_item.created_at,
                ),
            )

    def load_applications(self) -> list[ApplicationItem]:
        with self._connect() as conn:
            rows = conn.execute("SELECT data_json FROM applications ORDER BY rowid ASC").fetchall()
        return [ApplicationItem.model_validate_json(r["data_json"]) for r in rows]

    def add_donation(
        self,
        pet_id: Optional[str],
        pet_name: str,
        donor_name: str,
        amount: float,
        category: str,
        comment: str = "",
        currency: str = "BYN",
        user_id: Optional[str] = None,
    ) -> dict:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        with self._connect() as conn:
            seq = conn.execute("SELECT COUNT(*) FROM donations").fetchone()[0] + 1
            don_id = f"don_{seq:04d}_{int(datetime.now().timestamp())}"
            conn.execute(
                """
                INSERT INTO donations (id, pet_id, pet_name, donor_name, user_id, amount, currency, category, comment, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (don_id, pet_id, pet_name, donor_name, user_id, round(float(amount), 2), currency, category, comment, now),
            )
        return {
            "id": don_id,
            "pet_id": pet_id,
            "pet_name": pet_name,
            "donor_name": donor_name,
            "user_id": user_id,
            "amount": round(float(amount), 2),
            "currency": currency,
            "category": category,
            "comment": comment,
            "created_at": now,
        }

    def add_expense(
        self,
        pet_id: Optional[str],
        pet_name: str,
        category: str,
        title: str,
        amount: float,
        receipt_note: str = "",
        currency: str = "BYN",
        created_by: Optional[str] = None,
    ) -> dict:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        with self._connect() as conn:
            seq = conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] + 1
            exp_id = f"exp_{seq:04d}_{int(datetime.now().timestamp())}"
            conn.execute(
                """
                INSERT INTO expenses (id, pet_id, pet_name, category, title, amount, currency, receipt_note, created_by, spent_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (exp_id, pet_id, pet_name, category, title, round(float(amount), 2), currency, receipt_note, created_by, now),
            )
        return {
            "id": exp_id,
            "pet_id": pet_id,
            "pet_name": pet_name,
            "category": category,
            "title": title,
            "amount": round(float(amount), 2),
            "currency": currency,
            "receipt_note": receipt_note,
            "created_by": created_by,
            "spent_at": now,
        }

    def get_donations_by_pet(self) -> dict[str, float]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT pet_id, COALESCE(SUM(amount), 0) AS total FROM donations WHERE pet_id IS NOT NULL GROUP BY pet_id"
            ).fetchall()
        return {r["pet_id"]: round(float(r["total"]), 2) for r in rows}

    def list_categories_detailed(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT name, COALESCE(target_amount, 0) AS target_amount FROM charity_categories ORDER BY rowid ASC"
            ).fetchall()
        if rows:
            return [
                {"name": r["name"], "target_amount": round(float(r["target_amount"]), 2)}
                for r in rows
            ]
        return [
            {"name": name, "target_amount": 0.0}
            for name in ("Корм", "Лечение", "Передержка", "Стерилизация")
        ]

    def list_categories(self) -> list[str]:
        return [c["name"] for c in self.list_categories_detailed()]

    def category_exists(self, name: str) -> bool:
        clean = (name or "").strip()
        if not clean:
            return False
        return any(c.casefold() == clean.casefold() for c in self.list_categories())

    def add_category(
        self, name: str, target_amount: float, created_by: Optional[str] = None
    ) -> str:
        clean = (name or "").strip()
        for existing in self.list_categories():
            if existing.casefold() == clean.casefold():
                raise ValueError(f"Статья «{existing}» уже существует.")
        with self._connect() as conn:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                "INSERT INTO charity_categories (name, target_amount, created_by, created_at) VALUES (?, ?, ?, ?)",
                (clean, round(float(target_amount), 2), created_by, now),
            )
        return clean

    def get_donations_by_user(self, user_id: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM donations WHERE user_id = ? ORDER BY rowid DESC",
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_charity_summary(self) -> dict:
        with self._connect() as conn:
            total_donated = float(conn.execute("SELECT COALESCE(SUM(amount), 0) FROM donations").fetchone()[0])
            total_spent = float(conn.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses").fetchone()[0])
            donations_count = int(conn.execute("SELECT COUNT(*) FROM donations").fetchone()[0])
            expenses_count = int(conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0])

            don_cats = conn.execute(
                "SELECT category, COALESCE(SUM(amount), 0) AS total FROM donations GROUP BY category"
            ).fetchall()
            exp_cats = conn.execute(
                "SELECT category, COALESCE(SUM(amount), 0) AS total FROM expenses GROUP BY category"
            ).fetchall()

            recent_donations = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM donations ORDER BY rowid DESC LIMIT 30"
                ).fetchall()
            ]
            recent_expenses = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM expenses ORDER BY rowid DESC LIMIT 30"
                ).fetchall()
            ]

        don_map = {r["category"]: round(float(r["total"]), 2) for r in don_cats}
        exp_map = {r["category"]: round(float(r["total"]), 2) for r in exp_cats}
        cat_details = self.list_categories_detailed()
        target_map = {c["name"]: c["target_amount"] for c in cat_details}
        all_cats = sorted(
            set(don_map.keys())
            | set(exp_map.keys())
            | set(target_map.keys())
            | {"Корм", "Лечение", "Передержка", "Стерилизация"}
        )

        by_category = [
            {
                "category": cat,
                "donated": don_map.get(cat, 0.0),
                "spent": exp_map.get(cat, 0.0),
                "balance": round(don_map.get(cat, 0.0) - exp_map.get(cat, 0.0), 2),
                "target_amount": target_map.get(cat, 0.0),
            }
            for cat in all_cats
        ]

        return {
            "currency": "BYN",
            "total_donated": round(total_donated, 2),
            "total_spent": round(total_spent, 2),
            "balance": round(total_donated - total_spent, 2),
            "donations_count": donations_count,
            "expenses_count": expenses_count,
            "by_category": by_category,
            "recent_donations": recent_donations,
            "recent_expenses": recent_expenses,
        }
