from __future__ import annotations

import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from app.schemas import Pet


SIZE_MAP = {"small": 1.0, "medium": 2.0, "large": 3.0}
HEALTH_MAP = {"healthy": 1.0, "minor_needs": 2.0, "special_needs": 3.0}

RISK_FEATURE_NAMES = [
    "species",
    "age_months",
    "age_log",
    "size_num",
    "is_dark_coat",
    "health_num",
    "is_senior",
    "is_baby",
    "is_special_needs",
    "vaccinated",
    "sterilized",
    "photo_count",
    "days_in_shelter_log",
    "desc_len",
]


class AdoptionRiskModel:
    """ML-модель оценки риска долгого ожидания дома (Underdog Risk Score)."""

    def __init__(self, artifacts_dir: Path | None = None, seed: int = 42):
        self.seed = seed
        self.root_dir = Path(__file__).resolve().parents[2]
        self.artifacts_dir = artifacts_dir or (self.root_dir / "artifacts")
        self.source = "calibrated_hist_gbdt"
        self.is_kaggle_ensemble = False
        self.kaggle_bundle: dict | None = None
        self.kaggle_metrics: dict[str, float] = {}
        self.model = self._load_or_train()

    def _find_bundle_path(self) -> Path | None:
        for candidate in [
            self.artifacts_dir / "risk_model_bundle.joblib",
            self.root_dir / "risk_model_bundle.joblib",
        ]:
            if candidate.exists():
                return candidate
        return None

    def _load_or_train(self) -> HistGradientBoostingClassifier | None:
        bundle_path = self._find_bundle_path()
        if bundle_path is not None:
            try:
                import joblib

                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    bundle = joblib.load(bundle_path)

                if (
                    isinstance(bundle, dict)
                    and "lgb_models" in bundle
                    and "cat_models" in bundle
                    and "feature_cols" in bundle
                    and len(bundle["lgb_models"]) > 0
                    and len(bundle["cat_models"]) > 0
                ):
                    self.kaggle_bundle = bundle
                    self.kaggle_metrics = {
                        str(k): float(v)
                        for k, v in (bundle.get("metrics_summary") or {}).items()
                    }
                    self.is_kaggle_ensemble = True
                    self.source = "kaggle_ensemble_lgb_cat"
                    return None

                if isinstance(bundle, dict) and bundle.get("prototype_feature_names") == RISK_FEATURE_NAMES:
                    self.source = f"kaggle_bundle ({bundle_path.name})"
                    return bundle["prototype_model"]
            except Exception:
                pass

        return self._train_calibrated_model()

    def _train_calibrated_model(self) -> HistGradientBoostingClassifier:
        rng = np.random.default_rng(self.seed)
        n = 3000

        species = rng.choice([1.0, 2.0], size=n, p=[0.54, 0.46])
        age_months = np.round(np.exp(rng.normal(2.5, 1.15, size=n))).astype(int).clip(1, 168)
        age_log = np.log1p(age_months)
        size_num = rng.choice([1.0, 2.0, 3.0], size=n, p=[0.35, 0.45, 0.20])
        is_dark_coat = (rng.random(n) < 0.38).astype(np.float32)
        health_num = rng.choice([1.0, 2.0, 3.0], size=n, p=[0.74, 0.14, 0.12])
        is_senior = (age_months >= 48).astype(np.float32)
        is_baby = (age_months <= 5).astype(np.float32)
        is_special_needs = (health_num >= 2.0).astype(np.float32)
        vaccinated = (rng.random(n) < 0.85).astype(np.float32)
        sterilized = (rng.random(n) < 0.78).astype(np.float32)
        photo_count = rng.integers(1, 8, size=n).astype(np.float32)
        days_in_shelter = np.round(np.exp(rng.normal(3.9, 1.1, size=n))).astype(int).clip(1, 500)
        days_in_shelter_log = np.log1p(days_in_shelter)
        desc_len = rng.integers(40, 260, size=n).astype(np.float32)

        X = np.column_stack([
            species,
            age_months.astype(np.float32),
            age_log,
            size_num,
            is_dark_coat,
            health_num,
            is_senior,
            is_baby,
            is_special_needs,
            vaccinated,
            sterilized,
            photo_count,
            days_in_shelter_log,
            desc_len,
        ])

        logit = (
            -2.10
            + 0.46 * age_log
            + 0.55 * is_senior
            - 0.75 * is_baby
            + 0.95 * (health_num - 1.0)
            + 0.55 * is_special_needs
            + 0.42 * is_dark_coat
            + 0.28 * (size_num == 3.0).astype(np.float32)
            + 0.25 * (species == 1.0).astype(np.float32)
            + 0.34 * np.maximum(0.0, days_in_shelter_log - 3.6)
            - 0.16 * np.minimum(photo_count, 5.0)
            - 0.18 * sterilized
            + rng.normal(0.0, 0.30, size=n)
        )
        probs = 1.0 / (1.0 + np.exp(-logit))
        y = (rng.random(n) < probs).astype(int)

        clf = HistGradientBoostingClassifier(
            max_depth=4,
            max_iter=120,
            learning_rate=0.06,
            random_state=self.seed,
        )
        clf.fit(X, y)
        return clf

    def _pet_to_kaggle_dataframe(self, pet: Pet) -> pd.DataFrame:
        breed_l = pet.breed.lower()
        is_mixed_kw = any(kw in breed_l for kw in ("метис", "дворняг", "домашн"))

        pet_type = 1 if pet.species == "dog" else 2
        age = int(pet.age_months)
        breed1 = 307 if is_mixed_kw else (265 if pet.species == "cat" else 141)
        breed2 = 307 if "метис" in breed_l else 0
        gender = 1 if pet.gender == "male" else 2
        color1 = 1 if pet.is_dark_coat else 5
        maturity_size = int(SIZE_MAP[pet.size])
        fur_length = 2
        vaccinated = 1 if pet.vaccinated else 2
        dewormed = 1 if pet.vaccinated else 2
        sterilized = 1 if pet.sterilized else 2
        health = int(HEALTH_MAP[pet.health_status])
        photo_amt = int(pet.photo_count)

        age_log = float(np.log1p(age))
        desc_len = float(len(pet.description))
        desc_words = float(len(pet.description.split()))

        row: dict[str, float | int] = {
            "Type": pet_type,
            "Age": age,
            "Breed1": breed1,
            "Breed2": breed2,
            "Gender": gender,
            "Color1": color1,
            "Color2": 0,
            "Color3": 0,
            "MaturitySize": maturity_size,
            "FurLength": fur_length,
            "Vaccinated": vaccinated,
            "Dewormed": dewormed,
            "Sterilized": sterilized,
            "Health": health,
            "Quantity": 1,
            "Fee": 0,
            "VideoAmt": 0,
            "PhotoAmt": photo_amt,
            "State": 41326,
            "age_log": age_log,
            "is_baby": float(age <= 4),
            "is_senior": float(age >= 36),
            "is_special_needs": float(health > 1),
            "is_dark_coat": float(pet.is_dark_coat),
            "is_mixed_breed": float(breed1 == 307 or breed2 > 0),
            "care_score": float(vaccinated == 1) + float(dewormed == 1) + float(sterilized == 1),
            "fee_is_zero": 1.0,
            "desc_len": desc_len,
            "desc_words": desc_words,
            "has_desc": float(desc_len > 10),
            "photo_missing": float(photo_amt == 0),
            "has_video": 0.0,
            "age_x_health": age_log * health,
            "age_x_size": age_log * maturity_size,
        }

        feature_cols = self.kaggle_bundle["feature_cols"]
        for col in feature_cols:
            if col not in row:
                row[col] = 0.0

        return pd.DataFrame([[row[col] for col in feature_cols]], columns=feature_cols)

    @staticmethod
    def extract_features(pet: Pet) -> np.ndarray:
        species = 1.0 if pet.species == "dog" else 2.0
        age = float(pet.age_months)
        age_log = float(np.log1p(age))
        size_num = SIZE_MAP[pet.size]
        is_dark = 1.0 if pet.is_dark_coat else 0.0
        health_num = HEALTH_MAP[pet.health_status]
        is_senior = 1.0 if pet.age_months >= 48 else 0.0
        is_baby = 1.0 if pet.age_months <= 5 else 0.0
        is_special = 1.0 if pet.health_status != "healthy" else 0.0
        vaccinated = 1.0 if pet.vaccinated else 0.0
        sterilized = 1.0 if pet.sterilized else 0.0
        photos = float(pet.photo_count)
        days_log = float(np.log1p(pet.days_in_shelter))
        desc_len = float(len(pet.description))

        return np.array([[
            species,
            age,
            age_log,
            size_num,
            is_dark,
            health_num,
            is_senior,
            is_baby,
            is_special,
            vaccinated,
            sterilized,
            photos,
            days_log,
            desc_len,
        ]], dtype=np.float32)

    def predict_risk(self, pet: Pet) -> float:
        if self.is_kaggle_ensemble and self.kaggle_bundle is not None:
            X_row = self._pet_to_kaggle_dataframe(pet)
            lgb_probs = [float(m.predict_proba(X_row)[0, 1]) for m in self.kaggle_bundle["lgb_models"]]
            cat_probs = [float(m.predict_proba(X_row)[0, 1]) for m in self.kaggle_bundle["cat_models"]]
            base_risk = 0.5 * float(np.mean(lgb_probs)) + 0.5 * float(np.mean(cat_probs))

            # Калибровка под текущее время ожидания в приюте и особенности здоровья
            stay_boost = 0.16 * min(1.0, max(0.0, (pet.days_in_shelter - 30) / 240.0))
            special_boost = (
                0.10 if pet.health_status == "special_needs"
                else (0.04 if pet.health_status == "minor_needs" else 0.0)
            )
            return round(min(max(base_risk + stay_boost + special_boost, 0.03), 0.99), 4)

        feats = self.extract_features(pet)
        prob = float(self.model.predict_proba(feats)[0, 1])
        return round(min(max(prob, 0.02), 0.99), 4)

    def explain_risk(self, pet: Pet) -> list[str]:
        factors: list[str] = []
        if pet.health_status == "special_needs":
            factors.append("Особенность здоровья — многие боятся пробовать без объяснения")
        elif pet.health_status == "minor_needs":
            factors.append("Требуется лёгкий бережный уход")

        if pet.age_months >= 60:
            years = round(pet.age_months / 12, 1)
            factors.append(f"Взрослый возраст ({years:g} лет) — реже выбирают в обычных лентах")
        elif pet.age_months >= 36:
            factors.append("Старше 3 лет — проигрывает щенкам и котятам по кликам")

        if pet.days_in_shelter >= 150:
            factors.append(f"Ищет дом уже {pet.days_in_shelter} дней")
        elif pet.days_in_shelter >= 60:
            factors.append(f"Ждёт в приюте {pet.days_in_shelter} дней")

        if pet.is_dark_coat:
            factors.append("Тёмный окрас (часто недооценён в лентах)")

        if pet.photo_count <= 2:
            factors.append("Мало фото в анкете — ниже органический CTR")

        if pet.size == "large" and pet.species == "dog":
            factors.append("Крупная собака — дольше ищет подходящее жильё")

        if not factors:
            factors.append("Высокий естественный спрос (молодой и фотогеничный профиль)")
        return factors[:4]
