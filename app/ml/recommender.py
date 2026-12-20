from __future__ import annotations

from datetime import datetime
import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.ml.data_seed import get_seed_pets
from app.ml.risk_model import AdoptionRiskModel, SIZE_MAP

if TYPE_CHECKING:
    from app.db import Database
from app.schemas import (
    ApplicationItem,
    ChatMessage,
    ChatSenderType,
    NewPetCreate,
    Pet,
    PetAssistRequest,
    PetAssistResponse,
    PortraitPetMatch,
    RecommendationItem,
    RecommendationScores,
    RecommendationsResponse,
    RecModeType,
    SwipeActionType,
    SwipeResponse,
    TastePortraitResponse,
    UserProfile,
)


@dataclass
class UserSessionState:
    profile: UserProfile
    swiped_ids: set[str] = field(default_factory=set)
    liked_ids: list[str] = field(default_factory=list)
    disliked_ids: list[str] = field(default_factory=list)
    helped_ids: list[str] = field(default_factory=list)
    pos_struct_vec: np.ndarray | None = None
    neg_struct_vec: np.ndarray | None = None
    pos_text_vec: np.ndarray | None = None
    neg_text_vec: np.ndarray | None = None
    openness_delta: float = 0.0
    vulnerable_impressions_seen: int = 0
    vulnerable_likes: int = 0


class FairPetRecommender:
    """3-слойная рекомендательная система «Дай Лапу» с поддержкой Fairness Re-ranking."""

    def __init__(self, risk_model: AdoptionRiskModel | None = None, db: Database | None = None):
        self.db = db
        self.risk_model = risk_model or AdoptionRiskModel()
        self.pets: list[Pet] = self.db.load_pets() if self.db is not None else get_seed_pets()
        self.pets_by_id: dict[str, Pet] = {p.id: p for p in self.pets}

        # Статистика по животным
        self.pet_stats: dict[str, dict[str, int]] = {
            p.id: {"impressions": self._initial_impressions(p), "likes": self._initial_likes(p), "helps": 0}
            for p in self.pets
        }
        self.pet_risks: dict[str, float] = {p.id: self.risk_model.predict_risk(p) for p in self.pets}

        # Пользователи и сессии
        self.sessions: dict[str, UserSessionState] = {
            "demo_user": UserSessionState(profile=UserProfile(user_id="demo_user"))
        }
        if self.db is not None:
            for uid, prof in self.db.load_profiles().items():
                self.sessions[uid] = UserSessionState(profile=prof)
            for uid, session in self.sessions.items():
                for pet_id, act in self.db.load_swipes(uid):
                    session.swiped_ids.add(pet_id)
                    if act == "like":
                        session.liked_ids.append(pet_id)
                    elif act == "help":
                        session.helped_ids.append(pet_id)
                        if pet_id in self.pet_stats:
                            self.pet_stats[pet_id]["helps"] += 1
                    else:
                        session.disliked_ids.append(pet_id)

        # Двусторонние заявки (отклики усыновителей -> решение хозяина -> чат)
        self.applications: dict[str, ApplicationItem] = {}
        self.application_order: list[str] = []
        self._app_seq: int = 0
        if self.db is not None:
            loaded_apps = self.db.load_applications()
            for app_item in loaded_apps:
                self.applications[app_item.id] = app_item
                self.application_order.insert(0, app_item.id)
            self._app_seq = len(loaded_apps)

        # Векторизация описаний и структурированных признаков
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=600)
        self.pet_text_matrix: np.ndarray = np.zeros((0, 0), dtype=np.float32)
        self.pet_struct_matrix: np.ndarray = np.zeros((0, 9), dtype=np.float32)
        self._rebuild_index()

    @staticmethod
    def _initial_impressions(pet: Pet) -> int:
        # Имитация исторической неравномерности до внедрения Fair-AI
        if pet.age_months <= 6 and pet.health_status == "healthy":
            return 45 + pet.photo_count * 4
        if pet.health_status != "healthy" or pet.age_months >= 60:
            return max(2, 10 - pet.photo_count)
        return 12 + pet.photo_count * 2

    @staticmethod
    def _initial_likes(pet: Pet) -> int:
        if pet.age_months <= 6 and pet.health_status == "healthy":
            return 18 + pet.photo_count * 2
        if pet.health_status != "healthy" or pet.age_months >= 60:
            return 1
        return 4

    @staticmethod
    def _pet_doc_text(pet: Pet) -> str:
        species_ru = "собака пёс щенок" if pet.species == "dog" else "кошка кот котёнок"
        health_ru = {
            "healthy": "здоров активный",
            "minor_needs": "лёгкий уход забота",
            "special_needs": "особенный бережный уход спокойный",
        }[pet.health_status]
        return (
            f"{pet.name} {species_ru} {pet.breed} {pet.color} {pet.city} "
            f"{health_ru} {pet.special_needs_note} {pet.description}"
        )

    @staticmethod
    def _pet_struct_vec(pet: Pet) -> np.ndarray:
        is_cat = 1.0 if pet.species == "cat" else 0.0
        is_dog = 1.0 if pet.species == "dog" else 0.0
        energy_norm = (pet.energy_level - 1) / 4.0
        alone_tol = min(max((pet.alone_hours_max - 2) / 10.0, 0.0), 1.0)
        apt_fit = 1.0 if pet.apartment_ok else 0.0
        kids_fit = 1.0 if pet.kids_ok else 0.0
        pets_fit = 1.0 if pet.other_pets_ok else 0.0
        simplicity = 1.0 - (pet.experience_needed - 1) / 2.0
        size_norm = (SIZE_MAP[pet.size] - 1.0) / 2.0
        return np.array(
            [is_cat, is_dog, energy_norm, alone_tol, apt_fit, kids_fit, pets_fit, simplicity, size_norm],
            dtype=np.float32,
        )

    def _rebuild_index(self) -> None:
        docs = [self._pet_doc_text(p) for p in self.pets]
        self.pet_text_matrix = self.vectorizer.fit_transform(docs).toarray().astype(np.float32)
        self.pet_struct_matrix = np.vstack([self._pet_struct_vec(p) for p in self.pets])

    def get_or_create_session(self, user_id: str) -> UserSessionState:
        if user_id not in self.sessions:
            profile = UserProfile(user_id=user_id)
            if self.db is not None and user_id.startswith("usr_"):
                self.db.save_profile(profile)
            self.sessions[user_id] = UserSessionState(profile=profile)
        return self.sessions[user_id]

    def update_profile(self, user_id: str, profile: UserProfile) -> UserProfile:
        session = self.get_or_create_session(user_id)
        profile.user_id = user_id
        session.profile = profile
        if self.db is not None:
            self.db.save_profile(profile)
        return session.profile

    def reset_session(self, user_id: str) -> UserSessionState:
        old = self.get_or_create_session(user_id)
        self.sessions[user_id] = UserSessionState(profile=old.profile)
        if self.db is not None:
            self.db.clear_swipes(user_id)
        to_remove = [aid for aid, app in self.applications.items() if app.user_id == user_id]
        for aid in to_remove:
            self.applications.pop(aid, None)
        self.application_order = [aid for aid in self.application_order if aid in self.applications]
        return self.sessions[user_id]

    def _passes_hard_filters(self, user: UserProfile, pet: Pet, swiped: set[str]) -> bool:
        if pet.id in swiped:
            return False
        if user.preferred_species != "any" and pet.species != user.preferred_species:
            return False
        if user.city and user.city != "Любой" and pet.city != user.city:
            return False
        if user.has_kids and not pet.kids_ok:
            return False
        if user.has_other_pets and not pet.other_pets_ok:
            return False
        if user.housing == "apartment" and not pet.apartment_ok:
            return False
        return True

    @staticmethod
    def _cosine_1d(a: np.ndarray | None, b: np.ndarray | None) -> float:
        if a is None or b is None:
            return 0.0
        na = float(np.linalg.norm(a))
        nb = float(np.linalg.norm(b))
        if na <= 1e-8 or nb <= 1e-8:
            return 0.0
        return float(np.dot(a, b) / (na * nb))

    def _compute_relevance(
        self,
        session: UserSessionState,
        pet_idx: int,
        pet: Pet,
        user_bio_vec: np.ndarray,
    ) -> tuple[float, float]:
        user = session.profile

        # 1) Совместимость по образу жизни
        energy_diff = abs(user.activity_level - pet.energy_level) / 4.0
        energy_match = 1.0 - energy_diff

        if user.hours_away <= pet.alone_hours_max:
            alone_match = 1.0
        else:
            alone_match = max(0.15, 1.0 - (user.hours_away - pet.alone_hours_max) * 0.22)

        exp_match = 1.0 if user.experience_level >= pet.experience_needed else 0.45

        struct_score = 0.42 * energy_match + 0.36 * alone_match + 0.22 * exp_match

        # 2) Текстовое сходство bio <-> анкета
        txt_sim = float(cosine_similarity(user_bio_vec, self.pet_text_matrix[pet_idx : pet_idx + 1])[0, 0])
        txt_score = min(max(txt_sim * 2.2, 0.0), 1.0)
        base_rel = 0.72 * struct_score + 0.28 * txt_score

        # 3) Контрастивный онлайн-пересчёт (Rocchio / EMA) по истории свайпов
        pet_struct = self.pet_struct_matrix[pet_idx]
        pet_text = self.pet_text_matrix[pet_idx]

        pos_term = 0.0
        if session.pos_struct_vec is not None:
            pos_struct_sim = self._cosine_1d(session.pos_struct_vec, pet_struct)
            pos_text_sim = self._cosine_1d(session.pos_text_vec, pet_text)
            pos_sim = 0.70 * pos_struct_sim + 0.30 * pos_text_sim
            pos_term = pos_sim - 0.55

        neg_term = 0.0
        if session.neg_struct_vec is not None:
            neg_struct_sim = self._cosine_1d(session.neg_struct_vec, pet_struct)
            neg_text_sim = self._cosine_1d(session.neg_text_vec, pet_text)
            neg_sim = 0.70 * neg_struct_sim + 0.30 * neg_text_sim
            neg_term = neg_sim - 0.55

        total_swipes = len(session.swiped_ids)
        if total_swipes > 0 and (session.pos_struct_vec is not None or session.neg_struct_vec is not None):
            ramp = min(1.0, 0.55 + 0.15 * total_swipes)
            raw_delta = 0.32 * ramp * (pos_term - 0.85 * neg_term)
            online_delta = float(np.clip(raw_delta, -0.22, 0.22))
        else:
            online_delta = 0.0

        rel = float(np.clip(base_rel + online_delta, 0.05, 0.99))
        return round(rel, 4), round(online_delta, 4)

    @staticmethod
    def _build_taste_insights(session: UserSessionState) -> list[str]:
        insights: list[str] = []
        pos = session.pos_struct_vec
        neg = session.neg_struct_vec

        if pos is not None and neg is not None:
            diff = pos - neg
            if diff[0] >= 0.25:
                insights.append("↑ Кошки")
            elif diff[0] <= -0.25:
                insights.append("↓ Кошки")
            if diff[1] >= 0.25:
                insights.append("↑ Собаки")
            elif diff[1] <= -0.25:
                insights.append("↓ Собаки")

            if diff[2] <= -0.18:
                insights.append("↑ Спокойный характер")
            elif diff[2] >= 0.18:
                insights.append("↑ Активный характер")

            if diff[8] <= -0.20:
                insights.append("↑ Небольшой размер")
            elif diff[8] >= 0.20:
                insights.append("↑ Крупный размер")
        elif pos is not None:
            if pos[0] >= 0.65:
                insights.append("↑ Кошки")
            elif pos[1] >= 0.65:
                insights.append("↑ Собаки")
            if pos[2] <= 0.35:
                insights.append("↑ Спокойный характер")
            elif pos[2] >= 0.65:
                insights.append("↑ Активный характер")
            if pos[8] <= 0.25:
                insights.append("↑ Небольшой размер")
            elif pos[8] >= 0.75:
                insights.append("↑ Крупный размер")
        elif neg is not None:
            if neg[0] >= 0.65:
                insights.append("↓ Кошки")
            elif neg[1] >= 0.65:
                insights.append("↓ Собаки")
            if neg[2] >= 0.65:
                insights.append("↓ Высокая активность")
            elif neg[2] <= 0.35:
                insights.append("↓ Слишком спокойные")
            if neg[8] >= 0.75:
                insights.append("↓ Крупный размер")

        if session.openness_delta >= 0.05:
            insights.append("↑ Открытость ко «Второму шансу»")
        elif session.openness_delta <= -0.04:
            insights.append("↓ Снижен фокус на «Второй шанс»")

        return insights[:4]

    @staticmethod
    def _popularity_bias(pet: Pet, stats: dict[str, int]) -> float:
        ctr = stats["likes"] / max(stats["impressions"], 1)
        youth_bonus = 0.22 if pet.age_months <= 6 else (0.08 if pet.age_months <= 18 else 0.0)
        photo_bonus = 0.025 * min(pet.photo_count, 6)
        dark_penalty = -0.06 if pet.is_dark_coat else 0.0
        health_penalty = -0.18 if pet.health_status == "special_needs" else (-0.07 if pet.health_status == "minor_needs" else 0.0)
        return 0.20 * ctr + youth_bonus + photo_bonus + dark_penalty + health_penalty

    @staticmethod
    def _build_reasons(user: UserProfile, pet: Pet, risk: float, is_quota: bool) -> list[str]:
        reasons: list[str] = []
        if pet.alone_hours_max >= user.hours_away:
            reasons.append(f"Комфортно переносит до {pet.alone_hours_max} ч дома")
        if abs(user.activity_level - pet.energy_level) <= 1:
            reasons.append("Совпадает уровень активности")
        if user.housing == "apartment" and pet.apartment_ok:
            reasons.append("Подходит для квартиры")
        if user.has_kids and pet.kids_ok:
            reasons.append("Дружелюбен к детям")
        if pet.vaccinated and pet.sterilized:
            reasons.append("Привит и стерилизован")

        if risk >= 0.55:
            if pet.days_in_shelter >= 120:
                reasons.insert(0, f"Второй шанс: ищет дом {pet.days_in_shelter} дней")
            elif pet.health_status == "special_needs":
                reasons.insert(0, "Особенный питомец — подходит вашему профилю")
            elif pet.age_months >= 48:
                reasons.insert(0, "Спокойный взрослый друг без сюрпризов")

        if is_quota and len(reasons) < 4:
            reasons.append("Выбран алгоритмом справедливых показов")

        return reasons[:4]

    def _effective_openness(self, session: UserSessionState) -> float:
        return round(min(max(session.profile.openness + session.openness_delta, 0.05), 1.0), 3)

    def _session_stats(self, session: UserSessionState) -> dict[str, float | int]:
        uid = session.profile.user_id
        user_apps = [self.applications[aid] for aid in self.application_order if self.applications[aid].user_id == uid]
        pending_cnt = sum(1 for a in user_apps if a.status == "pending")
        matched_cnt = sum(1 for a in user_apps if a.status == "matched")
        rejected_cnt = sum(1 for a in user_apps if a.status == "rejected")
        return {
            "swiped_count": len(session.swiped_ids),
            "likes_count": matched_cnt,
            "pending_count": pending_cnt,
            "matched_count": matched_cnt,
            "rejected_count": rejected_cnt,
            "helps_count": len(session.helped_ids),
            "dislikes_count": len(session.disliked_ids),
            "vulnerable_impressions_seen": session.vulnerable_impressions_seen,
            "vulnerable_likes": session.vulnerable_likes,
        }

    @staticmethod
    def _evaluate_adopter_fit(user: UserProfile, pet: Pet) -> tuple[list[str], list[str]]:
        highlights: list[str] = []
        warnings: list[str] = []

        if user.city == pet.city or user.city == "Любой":
            highlights.append(f"Живёт в одном городе ({pet.city})")
        else:
            warnings.append(f"Другой город: кандидат в {user.city}, питомец в {pet.city}")

        if user.hours_away <= pet.alone_hours_max:
            highlights.append(f"График подходит: отсутствует {user.hours_away} ч/день (допустимо до {pet.alone_hours_max} ч)")
        else:
            warnings.append(f"Риск одиночества: отсутствует {user.hours_away} ч при комфортных {pet.alone_hours_max} ч")

        if user.experience_level >= pet.experience_needed:
            highlights.append("Опыт кандидата достаточен для этого питомца")
        else:
            warnings.append("Питомцу желателен более опытный владелец")

        if abs(user.activity_level - pet.energy_level) <= 1:
            highlights.append("Совпадает уровень активности")
        elif pet.energy_level - user.activity_level >= 2:
            warnings.append("Питомец заметно активнее, чем образ жизни кандидата")

        if user.openness >= 0.65 and (pet.age_months >= 48 or pet.health_status != "healthy"):
            highlights.append(f"Высокая готовность ко «Второму шансу» ({round(user.openness * 100)}%)")

        if pet.health_status == "special_needs" and pet.special_needs_note:
            warnings.append(f"Важно обсудить уход: {pet.special_needs_note}")

        return highlights[:4], warnings[:3]

    def recommend(
        self,
        user_id: str,
        mode: RecModeType = "fair",
        alpha: float = 0.35,
        beta: float = 0.14,
        limit: int = 10,
    ) -> RecommendationsResponse:
        session = self.get_or_create_session(user_id)
        user = session.profile
        openness_eff = self._effective_openness(session)
        user_bio_vec = self.vectorizer.transform([user.bio or "дом друг"]).toarray().astype(np.float32)

        total_impressions = sum(s["impressions"] for s in self.pet_stats.values()) + 1

        # Шаг 1: жёсткие фильтры (если после жёстких фильтров 0, ослабляем фильтр города)
        candidate_indices = [
            idx for idx, p in enumerate(self.pets)
            if self._passes_hard_filters(user, p, session.swiped_ids)
        ]
        if not candidate_indices and user.city not in ("", "Любой"):
            relaxed_user = user.model_copy(update={"city": "Любой"})
            candidate_indices = [
                idx for idx, p in enumerate(self.pets)
                if self._passes_hard_filters(relaxed_user, p, session.swiped_ids)
            ]

        scored_entries: list[tuple[int, RecommendationItem]] = []
        for idx in candidate_indices:
            pet = self.pets[idx]
            stats = self.pet_stats[pet.id]
            rel, online_delta = self._compute_relevance(session, idx, pet, user_bio_vec)
            risk = self.pet_risks[pet.id]
            is_vuln = risk >= 0.55 or pet.age_months >= 48 or pet.health_status != "healthy"

            if mode == "baseline":
                pop_bias = self._popularity_bias(pet, stats)
                openness_boost = 0.0
                explore_boost = 0.0
                final_score = round(rel + pop_bias, 4)
            else:
                openness_boost = round(0.55 * alpha * risk * openness_eff, 4)
                ucb = min(1.0, math.sqrt(math.log(total_impressions + 2.0) / (stats["impressions"] + 1.0)))
                explore_boost = round(beta * ucb, 4)
                final_score = round(rel + openness_boost + explore_boost, 4)

            item = RecommendationItem(
                pet=pet,
                scores=RecommendationScores(
                    relevance=rel,
                    online_delta=online_delta,
                    risk_score=risk,
                    openness_boost=openness_boost,
                    explore_boost=explore_boost,
                    final_score=final_score,
                    is_vulnerable=is_vuln,
                    is_quota_slot=False,
                ),
                reasons=self._build_reasons(user, pet, risk, is_quota=False),
                risk_factors=self.risk_model.explain_risk(pet),
                impressions=stats["impressions"],
                likes=stats["likes"],
                helps=stats["helps"],
            )
            scored_entries.append((idx, item))

        if mode == "baseline":
            scored_entries.sort(key=lambda pair: pair[1].scores.final_score, reverse=True)
            selected_items = [pair[1] for pair in scored_entries[:limit]]
        else:
            # Сортируем по итоговому скору, а также гарантируем слоты для уязвимых по лучшему совпадению образа жизни
            by_final = sorted(scored_entries, key=lambda pair: pair[1].scores.final_score, reverse=True)
            vuln_by_rel = sorted(
                [pair for pair in scored_entries if pair[1].scores.is_vulnerable],
                key=lambda pair: pair[1].scores.relevance + pair[1].scores.explore_boost,
                reverse=True,
            )
            n_quota = min(len(vuln_by_rel), max(1, round(limit * 0.25))) if limit >= 3 else 0
            quota_picks = [pair[1] for pair in vuln_by_rel[:n_quota]]
            quota_ids = {it.pet.id for it in quota_picks}

            selected_items: list[RecommendationItem] = []
            used_ids: set[str] = set()
            q_iter = iter(quota_picks)
            r_iter = iter(pair[1] for pair in by_final)

            target_len = min(limit, len(by_final))
            for pos in range(target_len):
                picked: RecommendationItem | None = None
                # Ставим квотные слоты на позиции 1, 5, 9 (чтобы сразу были видны в демо)
                if (pos % 4 == 1) and n_quota > 0:
                    for cand in q_iter:
                        if cand.pet.id not in used_ids:
                            cand.scores.is_quota_slot = True
                            cand.reasons = self._build_reasons(user, cand.pet, cand.scores.risk_score, is_quota=True)
                            picked = cand
                            break
                if picked is None:
                    for cand in r_iter:
                        if cand.pet.id not in used_ids:
                            if cand.pet.id in quota_ids:
                                cand.scores.is_quota_slot = True
                            picked = cand
                            break
                if picked is not None:
                    selected_items.append(picked)
                    used_ids.add(picked.pet.id)

        return RecommendationsResponse(
            user_id=user_id,
            mode=mode,
            alpha=alpha,
            beta=beta,
            openness_effective=openness_eff,
            total_candidates=len(candidate_indices),
            items=selected_items,
            session_stats=self._session_stats(session),
            taste_insights=self._build_taste_insights(session),
        )

    def record_swipe(
        self,
        user_id: str,
        pet_id: str,
        action: SwipeActionType,
    ) -> SwipeResponse:
        if pet_id not in self.pets_by_id:
            raise KeyError(f"Pet '{pet_id}' not found")

        session = self.get_or_create_session(user_id)
        pet = self.pets_by_id[pet_id]
        pet_idx = self.pets.index(pet)
        stats = self.pet_stats[pet_id]
        prev_openness = self._effective_openness(session)

        stats["impressions"] += 1
        risk = self.pet_risks[pet_id]
        is_vuln = risk >= 0.55 or pet.age_months >= 48 or pet.health_status != "healthy"
        if is_vuln:
            session.vulnerable_impressions_seen += 1

        session.swiped_ids.add(pet_id)

        # Контрастивное онлайн-обучение (Rocchio / EMA) по struct и text векторам
        pet_struct = self.pet_struct_matrix[pet_idx]
        pet_text = self.pet_text_matrix[pet_idx]

        matched = False
        app_id: str | None = None
        app_status: Literal["pending", "matched", "rejected"] | None = None
        match_message = ""
        checklist: list[str] = []

        if action == "like":
            stats["likes"] += 1
            session.liked_ids.append(pet_id)
            user_bio_vec = self.vectorizer.transform([session.profile.bio or "дом друг"]).toarray().astype(np.float32)
            rel, _ = self._compute_relevance(session, pet_idx, pet, user_bio_vec)

            session.pos_struct_vec = (
                pet_struct.copy() if session.pos_struct_vec is None
                else 0.68 * session.pos_struct_vec + 0.32 * pet_struct
            )
            session.pos_text_vec = (
                pet_text.copy() if session.pos_text_vec is None
                else 0.68 * session.pos_text_vec + 0.32 * pet_text
            )
            if is_vuln:
                session.vulnerable_likes += 1
                session.openness_delta = min(0.25, session.openness_delta + 0.06)

            self._app_seq += 1
            app_id = f"app_{self._app_seq:04d}"
            app_status = "pending"
            highlights, warnings = self._evaluate_adopter_fit(session.profile, pet)
            checklist = self._adaptation_checklist(pet)
            app_item = ApplicationItem(
                id=app_id,
                user_id=user_id,
                pet=pet,
                adopter_profile=session.profile.model_copy(deep=True),
                status="pending",
                compatibility_score=rel,
                risk_score=risk,
                fit_highlights=highlights,
                fit_warnings=warnings,
                owner_feedback="",
                created_at=datetime.now().strftime("%H:%M"),
                adaptation_checklist=checklist,
                messages=[],
            )
            self.applications[app_id] = app_item
            self.application_order.insert(0, app_id)
            if self.db is not None:
                self.db.save_application(app_item)

            match_message = (
                f"Отклик отправлен в «{pet.shelter_name}»! "
                f"Если хозяин/куратор выберет вашу анкету — откроется чат."
            )
        elif action == "help":
            stats["helps"] += 1
            session.helped_ids.append(pet_id)
            session.pos_struct_vec = (
                pet_struct.copy() if session.pos_struct_vec is None
                else 0.85 * session.pos_struct_vec + 0.15 * pet_struct
            )
            session.pos_text_vec = (
                pet_text.copy() if session.pos_text_vec is None
                else 0.85 * session.pos_text_vec + 0.15 * pet_text
            )
            if is_vuln:
                session.openness_delta = min(0.25, session.openness_delta + 0.03)
            match_message = (
                f"Спасибо! Помощь для {pet.name} (репост / поддержка кормом) учтена "
                f"и повысила доверие к анкете."
            )
        else:
            session.disliked_ids.append(pet_id)
            session.neg_struct_vec = (
                pet_struct.copy() if session.neg_struct_vec is None
                else 0.68 * session.neg_struct_vec + 0.32 * pet_struct
            )
            session.neg_text_vec = (
                pet_text.copy() if session.neg_text_vec is None
                else 0.68 * session.neg_text_vec + 0.32 * pet_text
            )
            if is_vuln:
                session.openness_delta = max(-0.25, session.openness_delta - 0.04)

        if self.db is not None:
            self.db.save_swipe(user_id, pet_id, action)

        new_openness = self._effective_openness(session)
        return SwipeResponse(
            status="ok",
            action=action,
            pet=pet,
            matched=matched,
            application_id=app_id,
            application_status=app_status,
            match_message=match_message,
            adaptation_checklist=checklist,
            openness_effective=new_openness,
            openness_change=round(new_openness - prev_openness, 3),
            session_stats=self._session_stats(session),
            taste_insights=self._build_taste_insights(session),
        )

    @staticmethod
    def _adaptation_checklist(pet: Pet) -> list[str]:
        tips = [
            f"Подготовьте тихое место на первые 3–5 дней адаптации ({pet.shelter_name} передаст привычный корм на старт).",
            "Уточните у куратора расписание питания и любимые игрушки.",
        ]
        if pet.health_status != "healthy" and pet.special_needs_note:
            tips.append(f"Особенность ухода: {pet.special_needs_note}.")
        if pet.species == "dog":
            tips.append("На первые прогулки используйте надёжную шлейку и адресник.")
        else:
            tips.append("Поставьте лоток в спокойном месте и не торопите с обнимашками в первый вечер.")
        return tips

    def add_pet(self, payload: NewPetCreate) -> Pet:
        new_id = f"pet_custom_{len(self.pets) + 1:02d}"
        coat_palette = "#262930" if payload.is_dark_coat else "#c9854b"
        pet = Pet(
            id=new_id,
            name=payload.name.strip(),
            species=payload.species,
            breed=payload.breed.strip(),
            age_months=payload.age_months,
            size=payload.size,
            gender=payload.gender,
            color=payload.color.strip(),
            is_dark_coat=payload.is_dark_coat,
            health_status=payload.health_status,
            special_needs_note=payload.special_needs_note.strip(),
            vaccinated=payload.vaccinated,
            sterilized=payload.sterilized,
            kids_ok=payload.kids_ok,
            other_pets_ok=payload.other_pets_ok,
            apartment_ok=payload.apartment_ok,
            energy_level=payload.energy_level,
            alone_hours_max=payload.alone_hours_max,
            experience_needed=payload.experience_needed,
            days_in_shelter=payload.days_in_shelter,
            photo_count=payload.photo_count,
            city=payload.city.strip(),
            shelter_name=payload.shelter_name.strip(),
            curator_contact=payload.curator_contact.strip(),
            description=payload.description.strip(),
            image_url=payload.image_url,
            avatar_palette={
                "bg": "#eef5f0",
                "coat": coat_palette,
                "accent": "#2a9d8f",
                "trait": "scarf" if payload.health_status != "healthy" else "collar",
            },
        )
        self.pets.insert(0, pet)
        self.pets_by_id[pet.id] = pet
        self.pet_stats[pet.id] = {"impressions": 0, "likes": 0, "helps": 0}
        self.pet_risks[pet.id] = self.risk_model.predict_risk(pet)
        self._rebuild_index()
        if self.db is not None:
            self.db.save_pet(pet)
        return pet

    def assist_new_pet(self, req: PetAssistRequest) -> PetAssistResponse:
        temp_pet = Pet(
            id="preview",
            name=req.name,
            species=req.species,
            breed=req.breed,
            age_months=req.age_months,
            size=req.size,
            gender="male",
            color=req.color,
            is_dark_coat=req.is_dark_coat,
            health_status=req.health_status,
            special_needs_note=req.special_needs_note,
            vaccinated=req.vaccinated,
            sterilized=req.sterilized,
            kids_ok=req.kids_ok,
            other_pets_ok=req.other_pets_ok,
            apartment_ok=req.apartment_ok,
            energy_level=req.energy_level,
            alone_hours_max=req.alone_hours_max,
            days_in_shelter=req.days_in_shelter,
            photo_count=req.photo_count,
            description=req.raw_notes or "Спокойный домашний питомец ищет любящую семью.",
        )
        risk = self.risk_model.predict_risk(temp_pet)
        factors = self.risk_model.explain_risk(temp_pet)
        risk_level = "high" if risk >= 0.60 else ("medium" if risk >= 0.35 else "low")

        sp_word = "собака" if req.species == "dog" else "котик"
        if req.age_months >= 60:
            age_str = f"взрослый и мудрый ({round(req.age_months / 12, 1):g} лет)"
        elif req.age_months >= 12:
            age_str = f"{round(req.age_months / 12, 1):g} лет"
        else:
            age_str = f"{req.age_months} мес."

        calm_phrase = (
            "спокойный характер, ничего не портит дома"
            if req.energy_level <= 2
            else ("любит прогулки и активные игры" if req.energy_level >= 4 else "сбалансированный темперамент")
        )
        alone_phrase = f"комфортно ждёт хозяина до {req.alone_hours_max} часов"
        health_phrase = (
            f" Есть особенность: {req.special_needs_note}, но в быту полностью адаптирован."
            if req.health_status != "healthy" and req.special_needs_note
            else ""
        )
        notes_extra = f" {req.raw_notes.strip()}" if req.raw_notes.strip() else ""

        generated_description = (
            f"{req.name} ({sp_word}, {age_str}, окрас: {req.color.lower()}) — {calm_phrase}, {alone_phrase}. "
            f"{'Подходит для жизни в квартире. ' if req.apartment_ok else 'Идеален для частного дома. '}"
            f"{'Ладит с детьми. ' if req.kids_ok else ''}"
            f"{'Привит и стерилизован. ' if req.vaccinated and req.sterilized else ''}"
            f"{health_phrase}{notes_extra}"
        ).strip()

        tags = []
        if risk >= 0.55:
            tags.append("Приоритет «Второй шанс»")
        if req.apartment_ok:
            tags.append("Для квартиры")
        if req.energy_level <= 2:
            tags.append("Спокойный")
        if req.alone_hours_max >= 8:
            tags.append("Для работающих")
        if req.kids_ok:
            tags.append("Можно с детьми")

        return PetAssistResponse(
            risk_score=risk,
            risk_level=risk_level,
            risk_factors=factors,
            generated_description=generated_description,
            recommended_tags=tags[:5],
        )

    def list_catalog_with_risk(self) -> list[dict]:
        rows = []
        for p in self.pets:
            stats = self.pet_stats[p.id]
            risk = self.pet_risks[p.id]
            rows.append({
                "pet": p.model_dump(),
                "risk_score": risk,
                "is_vulnerable": risk >= 0.55 or p.age_months >= 48 or p.health_status != "healthy",
                "risk_factors": self.risk_model.explain_risk(p),
                "impressions": stats["impressions"],
                "likes": stats["likes"],
                "helps": stats["helps"],
            })
        return rows

    def list_applications(
        self,
        user_id: str | None = None,
        status: str | None = None,
    ) -> list[ApplicationItem]:
        items: list[ApplicationItem] = []
        for aid in self.application_order:
            app = self.applications.get(aid)
            if app is None:
                continue
            if user_id and app.user_id != user_id:
                continue
            if status and status != "all" and app.status != status:
                continue
            items.append(app)
        return items

    def decide_application(
        self,
        application_id: str,
        decision: Literal["approve", "reject"],
        feedback: str = "",
    ) -> ApplicationItem:
        app = self.applications.get(application_id)
        if app is None:
            raise KeyError(f"Application '{application_id}' not found")

        clean_fb = feedback.strip()
        if decision == "approve":
            app.status = "matched"
            app.owner_feedback = clean_fb or "Анкета отлично подходит! Будем рады знакомству."
            if not app.messages:
                app.messages.append(
                    ChatMessage(
                        id=f"msg_{len(app.messages) + 1:03d}",
                        sender="owner",
                        sender_name=f"{app.pet.shelter_name} ({app.pet.curator_contact})",
                        text=(
                            f"Здравствуйте! Мы посмотрели вашу анкету — вы отлично подходите для {app.pet.name}. "
                            f"{app.owner_feedback} Когда вам удобно пообщаться и познакомиться?"
                        ),
                        timestamp=datetime.now().strftime("%H:%M"),
                    )
                )
        else:
            app.status = "rejected"
            app.owner_feedback = clean_fb or "Спасибо за отклик! Сейчас ищем немного другие условия для этого питомца."
        if self.db is not None:
            self.db.save_application(app)
        return app

    def send_chat_message(
        self,
        application_id: str,
        sender: ChatSenderType,
        text: str,
    ) -> ChatMessage:
        app = self.applications.get(application_id)
        if app is None:
            raise KeyError(f"Application '{application_id}' not found")
        if app.status != "matched":
            raise PermissionError("Чат доступен только после взаимного выбора (одобрения хозяина)")

        sender_name = (
            "Вы (кандидат)"
            if sender == "adopter"
            else f"{app.pet.shelter_name} ({app.pet.curator_contact})"
        )
        msg = ChatMessage(
            id=f"msg_{len(app.messages) + 1:03d}",
            sender=sender,
            sender_name=sender_name,
            text=text.strip(),
            timestamp=datetime.now().strftime("%H:%M"),
        )
        app.messages.append(msg)
        if self.db is not None:
            self.db.save_application(app)
        return msg

    def list_chats(self, user_id: str) -> list[ApplicationItem]:
        return [
            app for app in self.list_applications(user_id=user_id, status="matched")
        ]

    def get_matches(self, user_id: str) -> dict:
        session = self.get_or_create_session(user_id)
        apps = self.list_applications(user_id=user_id)
        pending = [a.model_dump() for a in apps if a.status == "pending"]
        matched = [a.model_dump() for a in apps if a.status == "matched"]
        rejected = [a.model_dump() for a in apps if a.status == "rejected"]
        helped = [
            {
                "pet": self.pets_by_id[pid].model_dump(),
                "risk_score": self.pet_risks[pid],
            }
            for pid in session.helped_ids
            if pid in self.pets_by_id
        ]
        return {
            "user_id": user_id,
            "pending": pending,
            "matched": matched,
            "rejected": rejected,
            "liked": matched,
            "helped": helped,
            "session_stats": self._session_stats(session),
        }

    def build_taste_portrait(self, user_id: str) -> TastePortraitResponse:
        session = self.get_or_create_session(user_id)
        user = session.profile
        swipes_count = len(session.swiped_ids)
        likes_count = len(session.liked_ids)
        helps_count = len(session.helped_ids)
        dislikes_count = len(session.disliked_ids)

        if swipes_count == 0:
            confidence_label = "По стартовой анкете (сделайте 3+ свайпа для точности)"
        elif swipes_count < 3:
            confidence_label = f"Начальный портрет (по {swipes_count} свайпам — продолжайте свайпать)"
        else:
            confidence_label = f"Уверенный портрет (по {swipes_count} свайпам)"

        prior_cat, prior_dog = (
            (0.90, 0.10) if user.preferred_species == "cat"
            else ((0.10, 0.90) if user.preferred_species == "dog" else (0.50, 0.50))
        )

        pos = session.pos_struct_vec
        neg = session.neg_struct_vec

        if user.preferred_species == "any" and (pos is not None or neg is not None):
            pos_cat, pos_dog = (float(pos[0]), float(pos[1])) if pos is not None else (prior_cat, prior_dog)
            neg_cat, neg_dog = (float(neg[0]), float(neg[1])) if neg is not None else (0.0, 0.0)
            w_swipe = min(0.85, 0.45 + 0.12 * swipes_count)
            raw_cat = max(0.05, (1.0 - w_swipe) * prior_cat + w_swipe * (pos_cat - 0.55 * neg_cat + 0.35))
            raw_dog = max(0.05, (1.0 - w_swipe) * prior_dog + w_swipe * (pos_dog - 0.55 * neg_dog + 0.35))
            cat_affinity_pct = int(round(raw_cat / (raw_cat + raw_dog) * 100))
            dog_affinity_pct = 100 - cat_affinity_pct
        else:
            cat_affinity_pct = int(round(prior_cat * 100))
            dog_affinity_pct = 100 - cat_affinity_pct

        base_e = (user.activity_level - 1) / 4.0
        e_norm = 0.35 * base_e + 0.65 * float(pos[2]) if pos is not None else base_e
        preferred_energy_pct = int(round(min(max(e_norm * 100, 10), 100)))
        preferred_energy_label = (
            "Спокойный" if e_norm <= 0.38 else ("Активный" if e_norm >= 0.65 else "Умеренный")
        )

        if pos is not None:
            sz = float(pos[8])
            preferred_size_label = "Небольшой" if sz <= 0.33 else ("Крупный" if sz >= 0.68 else "Средний")
        else:
            preferred_size_label = "Небольшой / средний" if user.housing == "apartment" else "Средний / крупный"

        openness_eff = self._effective_openness(session)
        openness_pct = int(round(openness_eff * 100))
        openness_delta_pct = int(round(session.openness_delta * 100))

        pos_ids = list(dict.fromkeys(session.liked_ids + session.helped_ids))
        vuln_pos = 0
        for pid in pos_ids:
            p = self.pets_by_id.get(pid)
            if p and (self.pet_risks[pid] >= 0.55 or p.age_months >= 48 or p.health_status != "healthy"):
                vuln_pos += 1
        vulnerable_like_share_pct = int(round((vuln_pos / len(pos_ids)) * 100)) if pos_ids else 0

        if openness_eff >= 0.70 and (vulnerable_like_share_pct >= 50 or swipes_count == 0):
            if e_norm <= 0.38 and cat_affinity_pct >= 60:
                archetype_title = "Хранитель тихого уюта и второго шанса"
                archetype_emoji = "🛋️"
            else:
                archetype_title = "Спасатель со вторым шансом"
                archetype_emoji = "💛"
        elif e_norm >= 0.65:
            archetype_title = "Напарник для приключений"
            archetype_emoji = "🏃"
        elif user.has_kids:
            archetype_title = "Семейный компаньон"
            archetype_emoji = "🏡"
        elif cat_affinity_pct >= 65:
            archetype_title = "Ценитель мурчащего уюта"
            archetype_emoji = "🐱"
        elif dog_affinity_pct >= 65:
            archetype_title = "Верный друг для прогулок"
            archetype_emoji = "🐕"
        else:
            archetype_title = "Гармоничный компаньон"
            archetype_emoji = "🐾"

        likes_traits: list[str] = []
        if cat_affinity_pct >= 62:
            likes_traits.append("Кошки и коты")
        elif dog_affinity_pct >= 62:
            likes_traits.append("Собаки и щенки")
        else:
            likes_traits.append("Одинаково открыты к кошкам и собакам")

        likes_traits.append(f"{preferred_energy_label} темперамент")
        likes_traits.append(f"Размер: {preferred_size_label.lower()}")
        if user.housing == "apartment":
            likes_traits.append("Адаптирован к квартире")
        if user.hours_away >= 8:
            likes_traits.append(f"Спокойно ждёт дома {user.hours_away}+ ч")
        if openness_eff >= 0.65:
            likes_traits.append("Готовность к взрослым и особенным")

        dislikes_traits: list[str] = []
        if neg is not None:
            if float(neg[0]) >= 0.60 and cat_affinity_pct < 50:
                dislikes_traits.append("Кошки (чаще пролистываете)")
            if float(neg[1]) >= 0.60 and dog_affinity_pct < 50:
                dislikes_traits.append("Собаки (чаще пролистываете)")
            if float(neg[2]) >= 0.60 and e_norm < 0.55:
                dislikes_traits.append("Слишком гиперактивные питомцы")
            elif float(neg[2]) <= 0.35 and e_norm > 0.55:
                dislikes_traits.append("Слишком пассивный характер")
            if float(neg[8]) >= 0.65 and preferred_size_label != "Крупный":
                dislikes_traits.append("Крупные питомцы")
            if session.openness_delta <= -0.04:
                dislikes_traits.append("Сложные случаи (снижен фокус)")
        if not dislikes_traits:
            dislikes_traits.append(
                "Явных антипатий пока нет — свайпы влево помогут уточнить портрет"
            )

        species_phrase = (
            "кошка или кот" if cat_affinity_pct >= 62
            else ("собака" if dog_affinity_pct >= 62 else "кошка или собака")
        )
        open_phrase = (
            "Вы не боитесь брать взрослых или особенных животных — алгоритм смело подбирает вам кандидатов со «Вторым шансом»."
            if openness_eff >= 0.65
            else "Вы предпочитаете более предсказуемых и простых в уходе питомцев без сложных медицинских особенностей."
        )
        skip_phrase = (
            f" При этом чаще пропускаете: {dislikes_traits[0].lower()}."
            if neg is not None and not dislikes_traits[0].startswith("Явных")
            else ""
        )
        narrative = (
            f"Ваш идеальный питомец сейчас — {species_phrase} с характером «{preferred_energy_label.lower()}» "
            f"(размер: {preferred_size_label.lower()}), который комфортно остаётся дома до {user.hours_away} ч/день. "
            f"{open_phrase}{skip_phrase}"
        )

        # Топ-3 лучших совпадения из каталога (без отклонённых дизлайком)
        user_bio_vec = self.vectorizer.transform([user.bio or "дом друг"]).toarray().astype(np.float32)
        disliked_set = set(session.disliked_ids)
        cand_indices = [
            idx for idx, p in enumerate(self.pets)
            if self._passes_hard_filters(user, p, disliked_set)
        ]
        if not cand_indices and user.city not in ("", "Любой"):
            relaxed = user.model_copy(update={"city": "Любой"})
            cand_indices = [
                idx for idx, p in enumerate(self.pets)
                if self._passes_hard_filters(relaxed, p, disliked_set)
            ]

        scored_top: list[tuple[float, Pet, float]] = []
        for idx in cand_indices:
            p = self.pets[idx]
            rel, _ = self._compute_relevance(session, idx, p, user_bio_vec)
            risk = self.pet_risks[p.id]
            sort_key = rel + (0.04 if p.id in pos_ids else 0.0) + 0.12 * risk * openness_eff
            scored_top.append((sort_key, p, rel))

        scored_top.sort(key=lambda t: t[0], reverse=True)
        top_matches: list[PortraitPetMatch] = []
        for _, p, rel in scored_top[:3]:
            reasons = self._build_reasons(user, p, self.pet_risks[p.id], is_quota=False)
            top_matches.append(
                PortraitPetMatch(
                    pet_id=p.id,
                    name=p.name,
                    species=p.species,
                    age_months=p.age_months,
                    image_url=p.image_url,
                    compatibility_pct=int(round(rel * 100)),
                    risk_pct=int(round(self.pet_risks[p.id] * 100)),
                    why_fit=reasons[0] if reasons else "Совпадает по анкете",
                )
            )

        return TastePortraitResponse(
            user_id=user_id,
            swipes_count=swipes_count,
            likes_count=likes_count,
            helps_count=helps_count,
            dislikes_count=dislikes_count,
            confidence_label=confidence_label,
            archetype_title=archetype_title,
            archetype_emoji=archetype_emoji,
            narrative=narrative,
            cat_affinity_pct=cat_affinity_pct,
            dog_affinity_pct=dog_affinity_pct,
            preferred_energy_label=preferred_energy_label,
            preferred_energy_pct=preferred_energy_pct,
            preferred_size_label=preferred_size_label,
            openness_pct=openness_pct,
            openness_delta_pct=openness_delta_pct,
            vulnerable_like_share_pct=vulnerable_like_share_pct,
            likes_traits=likes_traits[:5],
            dislikes_traits=dislikes_traits[:4],
            top_matches=top_matches,
        )
