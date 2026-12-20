from __future__ import annotations

import json
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.accounts import require_owner, session_user, router as accounts_router
from app.db import Database
from app.ml.recommender import FairPetRecommender
from app.ml.simulator import run_ab_simulation
from app.schemas import (
    ApplicationItem,
    CategoryCreate,
    ChatMessage,
    DonationCreate,
    ExpenseCreate,
    NewPetCreate,
    OwnerDecisionRequest,
    Pet,
    PetAssistRequest,
    PetAssistResponse,
    RecommendationsResponse,
    RecModeType,
    SendMessageRequest,
    SimulationRequest,
    SimulationResult,
    SwipeRequest,
    SwipeResponse,
    TastePortraitResponse,
    UserProfile,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
ARTIFACTS_DIR = BASE_DIR.parent / "artifacts"
CHARTS_DIR = ARTIFACTS_DIR / "charts"

app = FastAPI(
    title="Дай Лапу — Fair-AI Pet Adoption RecSys",
    description="Рекомендательная система с алгоритмом справедливых показов для поиска дома животным.",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
if CHARTS_DIR.exists():
    app.mount("/artifacts-charts", StaticFiles(directory=str(CHARTS_DIR)), name="artifacts_charts")

db = Database()
app.state.db = db
app.include_router(accounts_router)
recommender = FairPetRecommender(db=db)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [".".join(str(loc) for loc in err.get("loc", [])) for err in exc.errors()]
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "detail": "Проверьте корректность заполнения полей.",
            "fields": fields,
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "detail": str(exc.detail) if exc.detail else "Запрос не может быть выполнен.",
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "detail": "Произошла внутренняя ошибка сервера. Попробуйте ещё раз.",
        },
    )


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "db_connected": True,
        "pets_count": len(recommender.pets),
        "risk_model_source": recommender.risk_model.source,
        "is_kaggle_ensemble": recommender.risk_model.is_kaggle_ensemble,
        "kaggle_metrics": recommender.risk_model.kaggle_metrics,
    }


@app.get("/api/kaggle-report")
def get_kaggle_report() -> dict:
    metrics = dict(recommender.risk_model.kaggle_metrics)
    schema_path = ARTIFACTS_DIR / "feature_schema.json"
    if not metrics and schema_path.exists():
        try:
            metrics = json.loads(schema_path.read_text(encoding="utf-8")).get("metrics", {})
        except Exception:
            metrics = {}

    ab_summary = None
    ab_path = ARTIFACTS_DIR / "ab_simulation_summary.json"
    if ab_path.exists():
        try:
            ab_summary = json.loads(ab_path.read_text(encoding="utf-8"))
        except Exception:
            ab_summary = None

    chart_defs = [
        ("bias_audit_petfinder.png", "Bias Audit на реальном PetFinder (кто застревает в приюте)"),
        ("roc_pr_curves.png", "ROC-AUC и Precision-Recall кривые ансамбля LightGBM + CatBoost"),
        ("feature_importance_risk.png", "Top-15 признаков риска долгого ожидания (LightGBM)"),
        ("ab_fairness_comparison.png", "A/B сравнение на PetFinder (500 анкет) и Pareto-кривая"),
    ]
    charts = [
        {"title": title, "url": f"/artifacts-charts/{fname}"}
        for fname, title in chart_defs
        if (CHARTS_DIR / fname).exists()
    ]

    return {
        "is_kaggle_ensemble": recommender.risk_model.is_kaggle_ensemble,
        "model_source": recommender.risk_model.source,
        "metrics": metrics,
        "ab_summary": ab_summary,
        "charts": charts,
    }


@app.get("/api/profile/{user_id}", response_model=UserProfile)
def get_profile(request: Request, user_id: str) -> UserProfile:
    require_owner(request, user_id)
    return recommender.get_or_create_session(user_id).profile


@app.put("/api/profile/{user_id}", response_model=UserProfile)
def update_profile(request: Request, user_id: str, profile: UserProfile) -> UserProfile:
    require_owner(request, user_id)
    return recommender.update_profile(user_id, profile)


@app.get("/api/recommendations", response_model=RecommendationsResponse)
def get_recommendations(request: Request,
    user_id: str = Query(default="demo_user"),
    mode: RecModeType = Query(default="fair"),
    alpha: float = Query(default=0.35, ge=0.0, le=1.0),
    beta: float = Query(default=0.14, ge=0.0, le=0.5),
    limit: int = Query(default=10, ge=1, le=30),
) -> RecommendationsResponse:
    require_owner(request, user_id)
    return recommender.recommend(
        user_id=user_id,
        mode=mode,
        alpha=alpha,
        beta=beta,
        limit=limit,
    )


@app.post("/api/swipe", response_model=SwipeResponse)
def swipe_pet(request: Request, payload: SwipeRequest) -> SwipeResponse:
    require_owner(request, payload.user_id)
    try:
        return recommender.record_swipe(
            user_id=payload.user_id,
            pet_id=payload.pet_id,
            action=payload.action,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/session/reset")
def reset_session(request: Request, user_id: str = Query(default="demo_user")) -> dict:
    require_owner(request, user_id)
    session = recommender.reset_session(user_id)
    return {
        "status": "reset",
        "user_id": user_id,
        "profile": session.profile.model_dump(),
    }


@app.get("/api/pets")
def list_pets() -> dict:
    return {"items": recommender.list_catalog_with_risk()}


@app.get("/api/catalog")
def get_catalog(
    species: str = Query(default="all"),
    health_status: str = Query(default="all"),
    age_group: str = Query(default="all"),
    city: str = Query(default="all"),
    q: str = Query(default="", max_length=80),
    sort: str = Query(default="risk_desc"),
) -> dict:
    items = recommender.list_catalog_with_risk()
    raised_map = db.get_donations_by_pet()
    query = q.strip().lower()

    filtered: list[dict] = []
    for row in items:
        pet = row["pet"]
        if species != "all" and pet["species"] != species:
            continue
        if health_status != "all" and pet["health_status"] != health_status:
            continue
        if city != "all" and pet["city"] != city:
            continue
        if age_group == "young" and pet["age_months"] > 12:
            continue
        if age_group == "adult" and not (12 < pet["age_months"] < 60):
            continue
        if age_group == "senior" and pet["age_months"] < 60:
            continue
        if query:
            haystack = f"{pet['name']} {pet['breed']} {pet['color']} {pet['city']} {pet['description']}".lower()
            if query not in haystack:
                continue

        raised = raised_map.get(pet["id"], 0.0)
        goal = 250.0 if pet["health_status"] == "special_needs" else (150.0 if pet["health_status"] == "minor_needs" else 100.0)
        row_copy = dict(row)
        row_copy["donations_raised"] = raised
        row_copy["donation_goal"] = goal
        filtered.append(row_copy)

    if sort == "risk_desc":
        filtered.sort(key=lambda r: r["risk_score"], reverse=True)
    elif sort == "days_desc":
        filtered.sort(key=lambda r: r["pet"]["days_in_shelter"], reverse=True)
    elif sort == "age_asc":
        filtered.sort(key=lambda r: r["pet"]["age_months"])
    elif sort == "raised_asc":
        filtered.sort(key=lambda r: r["donations_raised"])

    return {"total": len(filtered), "items": filtered}


def _resolve_viewer(request: Request) -> dict:
    # Prefer the same Bearer token store used by /api/auth/* (website + Telegram).
    if request.headers.get("authorization"):
        uid = session_user(request)
        if uid:
            with db._connect() as conn:
                row = conn.execute("SELECT id, role FROM users WHERE id = ?", (uid,)).fetchone()
            if row:
                return {"id": row["id"], "role": row["role"]}
        return {"id": "", "role": "guest"}

    # Legacy/demo fallback for direct API tests without an Authorization header.
    role = (request.headers.get("X-User-Role") or "guest").strip().lower()
    uid = (request.headers.get("X-User-Id") or "").strip()
    if role not in ("guest", "user", "shelter", "admin") or (role != "guest" and not uid):
        role = "guest"
    return {"id": uid, "role": role}


def _is_owner_role(role: str) -> bool:
    return role in ("shelter", "admin")


@app.post("/api/donations")
def create_donation(payload: DonationCreate, request: Request) -> dict:
    viewer = _resolve_viewer(request)
    if not db.category_exists(payload.category):
        raise HTTPException(status_code=422, detail="Некорректная категория пожертвования.")
    pet_name = "Общий фонд приюта"
    if payload.pet_id:
        pet = recommender.pets_by_id.get(payload.pet_id)
        if pet is None:
            raise HTTPException(status_code=404, detail="Питомец не найден")
        pet_name = pet.name
        recommender.pet_stats[pet.id]["helps"] += 1

    donation = db.add_donation(
        pet_id=payload.pet_id,
        pet_name=pet_name,
        donor_name=payload.donor_name.strip() or "Анонимный друг",
        amount=payload.amount,
        category=payload.category,
        comment=payload.comment.strip(),
        user_id=None if viewer["role"] == "guest" else viewer["id"],
    )
    return {
        "status": "ok",
        "donation": donation,
        "charity_summary": _build_charity_summary(viewer),
    }


@app.post("/api/charity/expenses")
def create_expense(payload: ExpenseCreate, request: Request) -> dict:
    viewer = _resolve_viewer(request)
    if not _is_owner_role(viewer["role"]):
        raise HTTPException(
            status_code=403,
            detail="Добавлять расходы может только приют или администратор.",
        )
    if not db.category_exists(payload.category):
        raise HTTPException(status_code=422, detail="Некорректная категория расхода.")
    pet_name = "Общий фонд приюта"
    if payload.pet_id:
        pet = recommender.pets_by_id.get(payload.pet_id)
        if pet is None:
            raise HTTPException(status_code=404, detail="Питомец не найден")
        pet_name = pet.name

    expense = db.add_expense(
        pet_id=payload.pet_id,
        pet_name=pet_name,
        category=payload.category,
        title=payload.title.strip(),
        amount=payload.amount,
        receipt_note=payload.receipt_note.strip() or "Подтверждено куратором",
        created_by=viewer["id"],
    )
    return {
        "status": "ok",
        "expense": expense,
        "charity_summary": _build_charity_summary(viewer),
    }


@app.get("/api/charity/summary")
def get_charity_summary(request: Request) -> dict:
    return _build_charity_summary(_resolve_viewer(request))


@app.get("/api/charity/categories")
def get_charity_categories() -> dict:
    details = db.list_categories_detailed()
    return {
        "items": [c["name"] for c in details],
        "targets": {c["name"]: c["target_amount"] for c in details},
    }


@app.post("/api/charity/categories")
def create_charity_category(payload: CategoryCreate, request: Request) -> dict:
    viewer = _resolve_viewer(request)
    if not _is_owner_role(viewer["role"]):
        raise HTTPException(
            status_code=403,
            detail="Добавлять статьи может только приют или администратор.",
        )
    name = (payload.name or "").strip()
    if len(name) < 2 or len(name) > 40:
        raise HTTPException(status_code=422, detail="Название статьи должно быть от 2 до 40 символов.")
    target_amount = float(payload.target_amount or 0)
    if target_amount != target_amount or target_amount <= 0 or target_amount > 10_000_000:
        raise HTTPException(status_code=422, detail="Укажите цель сбора — сумму больше 0 BYN.")
    try:
        category = db.add_category(name, target_amount, created_by=viewer["id"])
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    details = db.list_categories_detailed()
    return {
        "status": "ok",
        "category": category,
        "target_amount": round(target_amount, 2),
        "items": [c["name"] for c in details],
        "targets": {c["name"]: c["target_amount"] for c in details},
    }


@app.get("/api/charity/me")
def get_charity_me(request: Request) -> dict:
    viewer = _resolve_viewer(request)
    if viewer["role"] == "guest":
        raise HTTPException(status_code=401, detail="Требуется вход в аккаунт.")

    donations = db.get_donations_by_user(viewer["id"])
    helped_ids = {d["pet_id"] for d in donations if d.get("pet_id")}
    helped_pets = []
    for pid in helped_ids:
        pet = recommender.pets_by_id.get(pid)
        if pet is not None:
            helped_pets.append(
                {"id": pet.id, "name": pet.name, "species": pet.species, "image_url": pet.image_url}
            )
    apps = recommender.list_applications(user_id=viewer["id"])
    return {
        "viewer": viewer,
        "total_donated": round(sum(float(d["amount"]) for d in donations), 2),
        "donations_count": len(donations),
        "donations": donations,
        "helped_pets": helped_pets,
        "applications": apps,
        "pending_count": sum(1 for a in apps if a.status == "pending"),
        "matched_count": sum(1 for a in apps if a.status == "matched"),
    }


def _build_charity_summary(viewer: dict | None = None) -> dict:
    viewer = viewer or {"id": "", "role": "guest"}
    summary = db.get_charity_summary()
    all_apps = recommender.list_applications()
    catalog = recommender.list_catalog_with_risk()
    summary["platform_totals"] = {
        "pets_count": len(catalog),
        "vulnerable_count": sum(1 for item in catalog if item["is_vulnerable"]),
        "matched_count": sum(1 for a in all_apps if a.status == "matched"),
        "pending_count": sum(1 for a in all_apps if a.status == "pending"),
        "total_helps": sum(item["helps"] for item in catalog),
    }
    summary["viewer"] = viewer
    if _is_owner_role(viewer["role"]):
        summary["scope"] = "owner"
        return summary

    # Public / adopter safe aggregate: no expenses, receipts or internal balance.
    summary["scope"] = "public"
    summary["total_spent"] = 0
    summary["expenses_count"] = 0
    summary["balance"] = 0
    for cat in summary["by_category"]:
        cat["spent"] = 0
        cat["balance"] = cat["donated"]
    summary["recent_expenses"] = []
    for donation in summary["recent_donations"]:
        donation["user_id"] = None
    return summary


@app.post("/api/pets", response_model=Pet)
def create_pet(payload: NewPetCreate) -> Pet:
    return recommender.add_pet(payload)


@app.post("/api/pets/assist", response_model=PetAssistResponse)
def assist_pet_listing(payload: PetAssistRequest) -> PetAssistResponse:
    return recommender.assist_new_pet(payload)


@app.post("/api/simulate", response_model=SimulationResult)
def simulate_ab(payload: SimulationRequest) -> SimulationResult:
    return run_ab_simulation(
        recommender=recommender,
        n_users=payload.n_users,
        swipes_per_user=payload.swipes_per_user,
        alpha=payload.alpha,
        beta=payload.beta,
    )


@app.get("/api/matches/{user_id}")
def get_matches(request: Request, user_id: str) -> dict:
    require_owner(request, user_id)
    return recommender.get_matches(user_id)


@app.get("/api/applications")
def list_applications(request: Request,
    user_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
) -> dict:
    if not user_id:
        user_id = session_user(request) or "demo_user"
    require_owner(request, user_id)
    all_apps = recommender.list_applications(user_id=user_id, status=None)
    filtered = recommender.list_applications(user_id=user_id, status=status)
    return {
        "items": [a.model_dump() for a in filtered],
        "pending_count": sum(1 for a in all_apps if a.status == "pending"),
        "matched_count": sum(1 for a in all_apps if a.status == "matched"),
    }


@app.post("/api/applications/{application_id}/decision", response_model=ApplicationItem)
def decide_application(request: Request, application_id: str, payload: OwnerDecisionRequest) -> ApplicationItem:
    application = recommender.applications.get(application_id)
    if application:
        require_owner(request, application.user_id)
    try:
        return recommender.decide_application(
            application_id=application_id,
            decision=payload.decision,
            feedback=payload.feedback,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/chats/{user_id}")
def list_chats(request: Request, user_id: str) -> dict:
    require_owner(request, user_id)
    chats = recommender.list_chats(user_id)
    return {"items": [c.model_dump() for c in chats]}


@app.post("/api/chats/{application_id}/messages", response_model=ChatMessage)
def send_chat_message(request: Request, application_id: str, payload: SendMessageRequest) -> ChatMessage:
    application = recommender.applications.get(application_id)
    if application:
        require_owner(request, application.user_id)
    try:
        return recommender.send_chat_message(
            application_id=application_id,
            sender=payload.sender,
            text=payload.text,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.get("/api/taste-portrait/{user_id}", response_model=TastePortraitResponse)
def get_taste_portrait(request: Request, user_id: str) -> TastePortraitResponse:
    require_owner(request, user_id)
    return recommender.build_taste_portrait(user_id)
