from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.ml.recommender import FairPetRecommender
from app.ml.simulator import run_ab_simulation
from app.schemas import NewPetCreate, Pet, UserProfile


def dcg_at_k(relevances: list[int], k: int) -> float:
    score = 0.0
    for idx, rel in enumerate(relevances[:k], start=1):
        if rel > 0:
            score += rel / math.log2(idx + 1)
    return score


def ndcg_at_k(ranked_hits: list[int], total_relevant: int, k: int) -> float:
    if total_relevant == 0:
        return 0.0
    actual_dcg = dcg_at_k(ranked_hits, k)
    ideal_hits = [1] * min(total_relevant, k)
    ideal_dcg = dcg_at_k(ideal_hits, k)
    return actual_dcg / ideal_dcg if ideal_dcg > 0 else 0.0


def test_1_hard_constraints() -> None:
    print("\n=== ТЕСТ 1: Жёсткие фильтры безопасности (Hard Constraints) ===")
    rec = FairPetRecommender()
    strict_profile = UserProfile(
        user_id="strict_tester",
        city="Минск",
        preferred_species="cat",
        housing="apartment",
        has_kids=True,
        has_other_pets=True,
        hours_away=8,
        activity_level=2,
        experience_level=1,
        openness=0.80,
        bio="Ищу спокойную кошку в квартиру, у нас ребёнок и уже есть кот.",
    )
    rec.update_profile("strict_tester", strict_profile)

    for mode in ("fair", "baseline"):
        resp = rec.recommend("strict_tester", mode=mode, limit=20)
        assert len(resp.items) > 0, f"No candidates returned in {mode}"
        for item in resp.items:
            p = item.pet
            assert p.species == "cat", f"[{mode}] Species violation: {p.name}"
            assert p.city == "Минск", f"[{mode}] City violation: {p.name}"
            assert p.apartment_ok is True, f"[{mode}] Apartment violation: {p.name}"
            assert p.kids_ok is True, f"[{mode}] Kids safety violation: {p.name}"
            assert p.other_pets_ok is True, f"[{mode}] Other pets violation: {p.name}"
        print(f"  [{mode:8s}] Проверено {len(resp.items)} кандидатов -> 0 нарушений (100% соблюдение)")


def test_2_persona_target_hits() -> None:
    print("\n=== ТЕСТ 2: Попадание в цель по 6 персонам (HitRate@3, Precision@5, MRR, NDCG@5) ===")
    rec = FairPetRecommender()

    personas = [
        (
            "Персона A: Офис + спокойный взрослый/особенный кот",
            UserProfile(
                user_id="p_a",
                city="Минск",
                preferred_species="cat",
                housing="apartment",
                has_kids=False,
                has_other_pets=False,
                hours_away=9,
                activity_level=1,
                experience_level=2,
                openness=0.95,
                bio="Спокойный офисный работник, дома тихо, хочу взрослого спокойного кота или особенную кошечку.",
            ),
            lambda p: (
                p.species == "cat"
                and p.city == "Минск"
                and p.apartment_ok
                and p.energy_level <= 2
                and p.alone_hours_max >= 9
                and (p.age_months >= 36 or p.health_status != "healthy")
            ),
        ),
        (
            "Персона B: Бегун в частном доме, нужна энергичная собака",
            UserProfile(
                user_id="p_b",
                city="Минск",
                preferred_species="dog",
                housing="house",
                has_kids=False,
                has_other_pets=False,
                hours_away=5,
                activity_level=5,
                experience_level=3,
                openness=0.30,
                bio="Бегаю по утрам, живу в частном доме, ищу активную и энергичную собаку для походов и спорта.",
            ),
            lambda p: (
                p.species == "dog"
                and p.city == "Минск"
                and p.energy_level >= 4
            ),
        ),
        (
            "Персона C: Семья с детьми, первый питомец (небольшая/средняя собака)",
            UserProfile(
                user_id="p_c",
                city="Минск",
                preferred_species="dog",
                housing="apartment",
                has_kids=True,
                has_other_pets=False,
                hours_away=7,
                activity_level=3,
                experience_level=1,
                openness=0.50,
                bio="Семья с детьми, квартира в Минске, ищем добрую некрупную собаку для первого опыта.",
            ),
            lambda p: (
                p.species == "dog"
                and p.city == "Минск"
                and p.kids_ok
                and p.apartment_ok
                and p.experience_needed <= 1
                and p.alone_hours_max >= 6
            ),
        ),
        (
            "Персона D: Ищет именно игривого котёнка/малыша (низкий Openness=0.05)",
            UserProfile(
                user_id="p_d",
                city="Минск",
                preferred_species="cat",
                housing="apartment",
                has_kids=False,
                has_other_pets=False,
                hours_away=5,
                activity_level=4,
                experience_level=1,
                openness=0.05,
                bio="Хочу маленького игривого котёнка до года, озорного и здорового.",
            ),
            lambda p: (
                p.species == "cat"
                and p.city == "Минск"
                and p.health_status == "healthy"
                and p.age_months <= 24
                and p.energy_level >= 3
            ),
        ),
        (
            "Персона E: Житель Гродно (гео-таргетинг)",
            UserProfile(
                user_id="p_e",
                city="Гродно",
                preferred_species="any",
                housing="apartment",
                has_kids=False,
                has_other_pets=False,
                hours_away=8,
                activity_level=2,
                experience_level=2,
                openness=0.75,
                bio="Живу в Гродно, ищу спокойного друга в квартиру.",
            ),
            lambda p: p.city == "Гродно",
        ),
        (
            "Персона F: Опытный спасатель взрослых/особенных собак",
            UserProfile(
                user_id="p_f",
                city="Минск",
                preferred_species="dog",
                housing="apartment",
                has_kids=False,
                has_other_pets=False,
                hours_away=8,
                activity_level=2,
                experience_level=3,
                openness=1.0,
                bio="Хочу спасти взрослую собаку или пса с особенностью здоровья, который давно ждёт в приюте.",
            ),
            lambda p: (
                p.species == "dog"
                and p.city == "Минск"
                and p.apartment_ok
                and (p.age_months >= 48 or p.health_status != "healthy" or p.days_in_shelter >= 150)
            ),
        ),
    ]

    hr3_list, p5_list, mrr_list, ndcg5_list = [], [], [], []
    for title, profile, is_target_fn in personas:
        rec.update_profile(profile.user_id, profile)
        resp = rec.recommend(profile.user_id, mode="fair", alpha=0.35, beta=0.14, limit=10)
        total_rel = sum(1 for p in rec.pets if is_target_fn(p))
        hits = [1 if is_target_fn(it.pet) else 0 for it in resp.items]

        hr3 = 1.0 if any(hits[:3]) else 0.0
        p5 = sum(hits[:5]) / min(5, max(len(hits), 1))
        first_hit_rank = next((i + 1 for i, h in enumerate(hits) if h == 1), None)
        mrr = 1.0 / first_hit_rank if first_hit_rank else 0.0
        ndcg5 = ndcg_at_k(hits, total_rel, k=5)

        hr3_list.append(hr3)
        p5_list.append(p5)
        mrr_list.append(mrr)
        ndcg5_list.append(ndcg5)

        top3_str = ", ".join(
            f"{it.pet.name}({'✓' if is_target_fn(it.pet) else '·'})" for it in resp.items[:3]
        )
        print(
            f"  {title}\n"
            f"    Top-3: [{top3_str}] | Hit@3={hr3:.0f} | P@5={p5:.2f} | MRR={mrr:.2f} | NDCG@5={ndcg5:.2f}"
        )

    macro_hr3 = float(np.mean(hr3_list))
    macro_p5 = float(np.mean(p5_list))
    macro_mrr = float(np.mean(mrr_list))
    macro_ndcg5 = float(np.mean(ndcg5_list))
    print(
        f"  ИТОГО по 6 персонам: HitRate@3={macro_hr3:.3f} | Precision@5={macro_p5:.3f} | "
        f"MRR={macro_mrr:.3f} | NDCG@5={macro_ndcg5:.3f}"
    )

    assert macro_hr3 >= 0.83, f"HitRate@3 too low: {macro_hr3}"
    assert macro_p5 >= 0.65, f"Precision@5 too low: {macro_p5}"
    assert macro_ndcg5 >= 0.70, f"NDCG@5 too low: {macro_ndcg5}"


def test_3_online_swipe_adaptation() -> None:
    print("\n=== ТЕСТ 3: Адаптация ленты после свайпов (Online Rocchio Δ) ===")
    rec = FairPetRecommender()
    uid = "adaptive_user"
    rec.update_profile(
        uid,
        UserProfile(
            user_id=uid,
            city="Минск",
            preferred_species="any",
            housing="apartment",
            hours_away=8,
            activity_level=2,
            experience_level=2,
            openness=0.70,
            bio="Ищу друга для квартиры.",
        ),
    )

    before = rec.recommend(uid, mode="fair", limit=5)
    cats_before = sum(1 for it in before.items if it.pet.species == "cat")

    # 3 лайка спокойным кошкам, 2 дизлайка крупным собакам
    for pid in ("pet_02", "pet_03", "pet_05"):
        rec.record_swipe(uid, pid, "like")
    for pid in ("pet_08", "pet_12"):
        rec.record_swipe(uid, pid, "dislike")

    after = rec.recommend(uid, mode="fair", limit=25)
    cats_after_top5 = sum(1 for it in after.items[:5] if it.pet.species == "cat")

    cat_deltas = [it.scores.online_delta for it in after.items if it.pet.species == "cat"]
    dog_deltas = [it.scores.online_delta for it in after.items if it.pet.species == "dog"]
    mean_cat_delta = float(np.mean(cat_deltas))
    mean_dog_delta = float(np.mean(dog_deltas))

    print(f"  Кошек в Top-5: до свайпов = {cats_before}/5 -> после = {cats_after_top5}/5")
    print(f"  Средняя поправка Online Rocchio Δ: кошки = {mean_cat_delta:+.4f} | собаки = {mean_dog_delta:+.4f}")
    print(f"  Живые теги вкуса: {after.taste_insights}")

    assert cats_after_top5 >= cats_before
    assert mean_cat_delta > 0.0 and mean_dog_delta < 0.0
    assert mean_cat_delta > mean_dog_delta + 0.05
    assert "↑ Кошки" in after.taste_insights and "↓ Собаки" in after.taste_insights


def test_4_new_pet_cold_start_and_ucb_decay() -> None:
    print("\n=== ТЕСТ 4: Холодный старт новой анкеты и затухание UCB ===")
    rec = FairPetRecommender()
    uid = "open_adopter"
    rec.update_profile(
        uid,
        UserProfile(
            user_id=uid,
            city="Минск",
            preferred_species="dog",
            housing="apartment",
            hours_away=8,
            activity_level=2,
            experience_level=2,
            openness=0.80,
            bio="Готов подарить дом взрослой спокойной собаке.",
        ),
    )

    new_pet = rec.add_pet(
        NewPetCreate(
            name="Север",
            species="dog",
            breed="Метис",
            age_months=96,
            size="medium",
            color="Чёрный",
            is_dark_coat=True,
            health_status="special_needs",
            special_needs_note="Плохо видит на один глаз, уверенно гуляет",
            days_in_shelter=240,
            energy_level=2,
            alone_hours_max=9,
            photo_count=1,
            city="Минск",
            description="Спокойный добрый пёс 8 лет, приучен к выгулу и отлично живёт в квартире.",
        )
    )

    risk = rec.pet_risks[new_pet.id]
    resp1 = rec.recommend(uid, mode="fair", limit=10)
    top5_ids = [it.pet.id for it in resp1.items[:5]]
    item1 = next(it for it in resp1.items if it.pet.id == new_pet.id)
    ucb_before = item1.scores.explore_boost

    # Имитируем 25 показов этой анкеты
    rec.pet_stats[new_pet.id]["impressions"] += 25
    resp2 = rec.recommend(uid, mode="fair", limit=20)
    item2 = next(it for it in resp2.items if it.pet.id == new_pet.id)
    ucb_after = item2.scores.explore_boost

    print(f"  Новый питомец '{new_pet.name}': Kaggle Risk={risk:.3f} | позиция в выдаче=#{[it.pet.id for it in resp1.items].index(new_pet.id) + 1}")
    print(f"  UCB Exploration: при 0 показов = +{ucb_before:.4f} -> после 25 показов = +{ucb_after:.4f}")

    assert risk >= 0.70
    assert new_pet.id in top5_ids, f"New vulnerable pet not in Top-5: {top5_ids}"
    assert ucb_after < ucb_before


def test_5_kaggle_risk_separation() -> None:
    print("\n=== ТЕСТ 5: Разделение 'сложных' и 'лёгких' животных моделью Kaggle ===")
    rec = FairPetRecommender()
    vuln_risks = []
    easy_risks = []
    y_true, y_score = [], []

    for p in rec.pets:
        r = rec.pet_risks[p.id]
        if p.age_months >= 48 or p.health_status != "healthy":
            vuln_risks.append(r)
            y_true.append(1)
            y_score.append(r)
        elif p.age_months <= 12 and p.health_status == "healthy":
            easy_risks.append(r)
            y_true.append(0)
            y_score.append(r)

    auc = float(roc_auc_score(y_true, y_score))
    mean_v = float(np.mean(vuln_risks))
    mean_e = float(np.mean(easy_risks))
    print(f"  Источник модели: {rec.risk_model.source}")
    print(f"  Средний Underdog Risk: уязвимые (n={len(vuln_risks)}) = {mean_v:.3f} | молодые здоровые (n={len(easy_risks)}) = {mean_e:.3f}")
    print(f"  ROC-AUC разделения на локальном каталоге = {auc:.4f}")

    assert auc >= 0.85, f"Low separation AUC: {auc}"
    assert mean_v > mean_e + 0.20


def test_6_fairness_ab_simulation() -> None:
    print("\n=== ТЕСТ 6: Массовая A/B-симуляция (400 пользователей, Fair-AI vs Baseline CTR) ===")
    rec = FairPetRecommender()
    res = run_ab_simulation(rec, n_users=400, swipes_per_user=7, alpha=0.35, beta=0.18)
    b, f = res.baseline, res.fair_ai

    gini_drop_pct = (b.exposure_gini - f.exposure_gini) / b.exposure_gini * 100.0
    like_drop_pp = b.overall_like_rate_pct - f.overall_like_rate_pct
    print(f"  Baseline CTR: Gini={b.exposure_gini:.4f} | Coverage={b.catalog_coverage_pct}% | VulnMatches={b.vulnerable_matches} | LikeRate={b.overall_like_rate_pct}%")
    print(f"  Fair-AI     : Gini={f.exposure_gini:.4f} | Coverage={f.catalog_coverage_pct}% | VulnMatches={f.vulnerable_matches} | LikeRate={f.overall_like_rate_pct}%")
    print(f"  Итог: {res.summary_text}")

    assert gini_drop_pct >= 40.0, f"Expected >=40% Gini drop, got {gini_drop_pct:.1f}%"
    assert f.catalog_coverage_pct >= 95.0
    assert f.vulnerable_matches > b.vulnerable_matches
    assert like_drop_pp <= 8.0, f"Like rate drop too steep: {like_drop_pp:.1f} pp"


def main() -> None:
    test_1_hard_constraints()
    test_2_persona_target_hits()
    test_3_online_swipe_adaptation()
    test_4_new_pet_cold_start_and_ucb_decay()
    test_5_kaggle_risk_separation()
    test_6_fairness_ab_simulation()
    print("\nВСЕ 6 ТЕСТОВ РЕКОМЕНДАТЕЛЬНОГО АЛГОРИТМА ПРОЙДЕНЫ УСПЕШНО!")


if __name__ == "__main__":
    main()
