from __future__ import annotations

import math
import numpy as np

from app.ml.recommender import FairPetRecommender
from app.schemas import PolicyMetrics, SimulationResult


def _gini(values: np.ndarray) -> float:
    arr = np.asarray(values, dtype=np.float64)
    if arr.size == 0 or np.all(arr == 0):
        return 0.0
    arr = np.sort(arr)
    n = len(arr)
    idx = np.arange(1, n + 1)
    return float(np.sum((2 * idx - n - 1) * arr) / (n * np.sum(arr)))


def run_ab_simulation(
    recommender: FairPetRecommender,
    n_users: int = 300,
    swipes_per_user: int = 7,
    alpha: float = 0.35,
    beta: float = 0.18,
    seed: int = 42,
) -> SimulationResult:
    """Быстрая детерминированная A/B-симуляция: Baseline CTR vs Fair-AI."""
    pets = recommender.pets
    n_pets = len(pets)
    if n_pets == 0:
        empty = PolicyMetrics(
            mode="empty",
            alpha=0.0,
            exposure_gini=0.0,
            catalog_coverage_pct=0.0,
            vulnerable_impression_share_pct=0.0,
            vulnerable_matches=0,
            vulnerable_match_rate_per_pet=0.0,
            overall_like_rate_pct=0.0,
        )
        return SimulationResult(baseline=empty, fair_ai=empty, pareto_curve=[], summary_text="Каталог пуст.")

    risks = np.array([recommender.pet_risks[p.id] for p in pets], dtype=np.float32)
    is_vuln = np.array(
        [
            (recommender.pet_risks[p.id] >= 0.55 or p.age_months >= 48 or p.health_status != "healthy")
            for p in pets
        ],
        dtype=bool,
    )
    is_baby_cute = np.array(
        [(p.age_months <= 6 and p.health_status == "healthy") for p in pets],
        dtype=np.float32,
    )
    visual_bias = np.array(
        [
            0.25 * is_baby_cute[i]
            + 0.03 * min(pets[i].photo_count, 6)
            - (0.08 if pets[i].is_dark_coat else 0.0)
            - (0.14 if pets[i].health_status == "special_needs" else 0.0)
            for i in range(n_pets)
        ],
        dtype=np.float32,
    )

    pet_energy = np.array([p.energy_level for p in pets], dtype=np.float32)
    pet_alone = np.array([p.alone_hours_max for p in pets], dtype=np.float32)
    pet_is_cat = np.array([1 if p.species == "cat" else 0 for p in pets], dtype=np.float32)
    pet_apt_ok = np.array([1 if p.apartment_ok else 0 for p in pets], dtype=np.float32)

    rng_users = np.random.default_rng(seed)
    u_pref_cat = rng_users.random(n_users) < 0.48
    u_activity = rng_users.integers(1, 6, size=n_users)
    u_hours_away = rng_users.integers(3, 11, size=n_users)
    u_openness = rng_users.beta(2.2, 2.3, size=n_users)  # Разнородные пользователи
    u_apartment = rng_users.random(n_users) < 0.85

    # Истинная совместимость (u, i)
    species_match = np.where(u_pref_cat[:, None], pet_is_cat[None, :], 1.0 - pet_is_cat[None, :])
    energy_match = 1.0 - np.abs(u_activity[:, None] - pet_energy[None, :]) / 4.0
    alone_match = np.where(
        u_hours_away[:, None] <= pet_alone[None, :],
        1.0,
        np.maximum(0.2, 1.0 - (u_hours_away[:, None] - pet_alone[None, :]) * 0.22),
    )
    apt_penalty = np.where(u_apartment[:, None] & (pet_apt_ok[None, :] == 0), 0.35, 1.0)

    true_rel = np.clip((0.40 * species_match + 0.32 * energy_match + 0.28 * alone_match) * apt_penalty, 0.05, 0.98)

    # Вероятность лайка пользователя в реальном мире:
    # Совместимость + визуальный байес - отсев уязвимых, но если есть openness + релевантность, человек лайкает!
    like_prob = np.clip(
        0.54 * true_rel
        + 0.22 * visual_bias[None, :]
        - 0.22 * is_vuln[None, :].astype(np.float32) * (1.0 - 0.92 * u_openness[:, None]),
        0.04,
        0.92,
    )

    k_swipes = min(swipes_per_user, n_pets)

    def simulate_policy(mode_name: str, a_val: float, b_val: float) -> PolicyMetrics:
        rng = np.random.default_rng(seed + 101)
        impressions = np.zeros(n_pets, dtype=int)
        likes = np.zeros(n_pets, dtype=int)
        total_likes = 0
        total_swipes = 0
        vuln_impressions = 0
        vuln_likes = 0

        for u in range(n_users):
            est_rel = np.clip(true_rel[u] + rng.normal(0.0, 0.03, size=n_pets), 0.0, 1.0)
            if mode_name == "baseline":
                ctr = likes / np.maximum(impressions, 1)
                scores = est_rel + 0.32 * visual_bias + 0.30 * ctr
                chosen = np.argsort(-scores)[:k_swipes]
            else:
                tot_imp = float(impressions.sum() + 1)
                ucb = np.minimum(1.0, np.sqrt(np.log(tot_imp + 2.0) / (impressions + 1.0)))
                scores = est_rel + 0.55 * a_val * risks * u_openness[u] + (b_val + 0.15) * ucb

                ranked = np.argsort(-scores)
                n_quota = min(int(is_vuln.sum()), max(1, round(k_swipes * 0.28)))
                vuln_by_rel = [i for i in np.argsort(-(est_rel + 0.30 * ucb)) if is_vuln[i]]
                quota_picks = vuln_by_rel[:n_quota]

                chosen_list: list[int] = []
                used: set[int] = set()
                q_it = iter(quota_picks)
                r_it = iter(ranked)
                for pos in range(k_swipes):
                    pick = None
                    if (pos % 4 == 1) and n_quota > 0:
                        for c in q_it:
                            if c not in used:
                                pick = int(c)
                                break
                    if pick is None:
                        for c in r_it:
                            if int(c) not in used:
                                pick = int(c)
                                break
                    if pick is not None:
                        chosen_list.append(pick)
                        used.add(pick)
                chosen = np.array(chosen_list, dtype=int)

            for pet_i in chosen:
                impressions[pet_i] += 1
                total_swipes += 1
                if is_vuln[pet_i]:
                    vuln_impressions += 1
                if rng.random() < like_prob[u, pet_i]:
                    likes[pet_i] += 1
                    total_likes += 1
                    if is_vuln[pet_i]:
                        vuln_likes += 1

        vuln_count = max(int(is_vuln.sum()), 1)
        return PolicyMetrics(
            mode=mode_name,
            alpha=round(a_val, 2),
            exposure_gini=round(_gini(impressions), 4),
            catalog_coverage_pct=round(float(np.mean(impressions >= 3) * 100.0), 1),
            vulnerable_impression_share_pct=round(float(vuln_impressions / max(total_swipes, 1) * 100.0), 1),
            vulnerable_matches=int(vuln_likes),
            vulnerable_match_rate_per_pet=round(float(vuln_likes / vuln_count), 2),
            overall_like_rate_pct=round(float(total_likes / max(total_swipes, 1) * 100.0), 1),
        )

    baseline = simulate_policy("baseline", 0.0, 0.0)
    fair_ai = simulate_policy("fair", alpha, beta)
    pareto_alphas = [0.0, 0.15, 0.30, 0.45, 0.60]
    pareto_curve = [simulate_policy("fair", a, beta) for a in pareto_alphas]

    gini_drop = round((baseline.exposure_gini - fair_ai.exposure_gini) / max(baseline.exposure_gini, 1e-6) * 100.0, 1)
    vuln_lift = round(fair_ai.vulnerable_matches / max(baseline.vulnerable_matches, 1), 2)
    like_diff = round(fair_ai.overall_like_rate_pct - baseline.overall_like_rate_pct, 1)
    sign = "+" if like_diff >= 0 else ""

    summary_text = (
        f"Fair-AI снизил неравенство показов (Gini) на {gini_drop}% "
        f"(с {baseline.exposure_gini} до {fair_ai.exposure_gini}), "
        f"увеличил мэтчи для взрослых и особенных животных в {vuln_lift}x "
        f"({baseline.vulnerable_matches} → {fair_ai.vulnerable_matches}) "
        f"при изменении общего Like Rate на {sign}{like_diff} п.п."
    )

    return SimulationResult(
        baseline=baseline,
        fair_ai=fair_ai,
        pareto_curve=pareto_curve,
        summary_text=summary_text,
    )
