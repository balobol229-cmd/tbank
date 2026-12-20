from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


SpeciesType = Literal["cat", "dog"]
SizeType = Literal["small", "medium", "large"]
GenderType = Literal["male", "female"]
HealthStatusType = Literal["healthy", "minor_needs", "special_needs"]
RecModeType = Literal["fair", "baseline"]
SwipeActionType = Literal["like", "dislike", "help"]
ApplicationStatusType = Literal["pending", "matched", "rejected"]
ChatSenderType = Literal["adopter", "owner"]


class Pet(BaseModel):
    id: str
    name: str
    species: SpeciesType
    breed: str
    age_months: int = Field(ge=1, le=240)
    size: SizeType
    gender: GenderType
    color: str
    is_dark_coat: bool = False
    health_status: HealthStatusType = "healthy"
    special_needs_note: str = ""
    vaccinated: bool = True
    sterilized: bool = True
    kids_ok: bool = True
    other_pets_ok: bool = True
    apartment_ok: bool = True
    energy_level: int = Field(ge=1, le=5, default=3)
    alone_hours_max: int = Field(ge=2, le=12, default=8)
    experience_needed: int = Field(ge=1, le=3, default=1)
    days_in_shelter: int = Field(ge=0, default=14)
    photo_count: int = Field(ge=0, default=3)
    city: str = "Минск"
    shelter_name: str = "Приют «Доброе сердце»"
    curator_contact: str = "@daylapu_minsk"
    description: str
    image_url: Optional[str] = None
    avatar_palette: dict[str, str] = Field(default_factory=dict)


class UserProfile(BaseModel):
    user_id: str = "demo_user"
    city: str = "Минск"
    preferred_species: Literal["any", "cat", "dog"] = "any"
    housing: Literal["apartment", "house"] = "apartment"
    has_kids: bool = False
    has_other_pets: bool = False
    hours_away: int = Field(ge=0, le=12, default=8)
    activity_level: int = Field(ge=1, le=5, default=3)
    experience_level: int = Field(ge=1, le=3, default=2)
    openness: float = Field(ge=0.0, le=1.0, default=0.72)
    bio: str = "Ищу спокойного или среднего по активности друга для квартиры в Минске. Готов заботиться и дать шанс взрослому или особенному питомцу."


class RecommendationScores(BaseModel):
    relevance: float
    online_delta: float = 0.0
    risk_score: float
    openness_boost: float
    explore_boost: float
    final_score: float
    is_vulnerable: bool
    is_quota_slot: bool


class RecommendationItem(BaseModel):
    pet: Pet
    scores: RecommendationScores
    reasons: list[str]
    risk_factors: list[str]
    impressions: int = 0
    likes: int = 0
    helps: int = 0


class RecommendationsResponse(BaseModel):
    user_id: str
    mode: RecModeType
    alpha: float
    beta: float
    openness_effective: float
    total_candidates: int
    items: list[RecommendationItem]
    session_stats: dict[str, float | int]
    taste_insights: list[str] = Field(default_factory=list)


class SwipeRequest(BaseModel):
    user_id: str = "demo_user"
    pet_id: str
    action: SwipeActionType
    mode: RecModeType = "fair"


class ChatMessage(BaseModel):
    id: str
    sender: ChatSenderType
    sender_name: str
    text: str
    timestamp: str


class ApplicationItem(BaseModel):
    id: str
    user_id: str
    pet: Pet
    adopter_profile: UserProfile
    status: ApplicationStatusType
    compatibility_score: float
    risk_score: float
    fit_highlights: list[str] = Field(default_factory=list)
    fit_warnings: list[str] = Field(default_factory=list)
    owner_feedback: str = ""
    created_at: str
    adaptation_checklist: list[str] = Field(default_factory=list)
    messages: list[ChatMessage] = Field(default_factory=list)


class OwnerDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    feedback: str = ""


class SendMessageRequest(BaseModel):
    sender: ChatSenderType = "adopter"
    text: str = Field(min_length=1, max_length=1000)


class SwipeResponse(BaseModel):
    status: str
    action: SwipeActionType
    pet: Pet
    matched: bool = False
    application_id: Optional[str] = None
    application_status: Optional[ApplicationStatusType] = None
    match_message: str = ""
    adaptation_checklist: list[str] = Field(default_factory=list)
    openness_effective: float
    openness_change: float = 0.0
    session_stats: dict[str, float | int]
    taste_insights: list[str] = Field(default_factory=list)


class NewPetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    species: SpeciesType
    breed: str = "Метис"
    age_months: int = Field(ge=1, le=240)
    size: SizeType = "medium"
    gender: GenderType = "male"
    color: str = "Чёрный"
    is_dark_coat: bool = False
    health_status: HealthStatusType = "healthy"
    special_needs_note: str = ""
    vaccinated: bool = True
    sterilized: bool = True
    kids_ok: bool = True
    other_pets_ok: bool = True
    apartment_ok: bool = True
    energy_level: int = Field(ge=1, le=5, default=3)
    alone_hours_max: int = Field(ge=2, le=12, default=8)
    experience_needed: int = Field(ge=1, le=3, default=1)
    days_in_shelter: int = Field(ge=0, default=30)
    photo_count: int = Field(ge=0, default=2)
    city: str = "Минск"
    shelter_name: str = "Волонтёрская передержка Минск"
    curator_contact: str = "@volunteer_minsk"
    description: str = Field(min_length=10)
    image_url: Optional[str] = None


class PetAssistRequest(BaseModel):
    name: str = "Барсик"
    species: SpeciesType = "cat"
    breed: str = "Метис"
    age_months: int = Field(ge=1, le=240, default=60)
    size: SizeType = "medium"
    color: str = "Чёрный"
    is_dark_coat: bool = True
    health_status: HealthStatusType = "healthy"
    special_needs_note: str = ""
    vaccinated: bool = True
    sterilized: bool = True
    kids_ok: bool = True
    other_pets_ok: bool = True
    apartment_ok: bool = True
    energy_level: int = Field(ge=1, le=5, default=2)
    alone_hours_max: int = Field(ge=2, le=12, default=9)
    days_in_shelter: int = Field(ge=0, default=120)
    photo_count: int = Field(ge=0, default=2)
    raw_notes: str = ""


class PetAssistResponse(BaseModel):
    risk_score: float
    risk_level: Literal["low", "medium", "high"]
    risk_factors: list[str]
    generated_description: str
    recommended_tags: list[str]


class SimulationRequest(BaseModel):
    n_users: int = Field(ge=50, le=1000, default=300)
    swipes_per_user: int = Field(ge=5, le=30, default=7)
    alpha: float = Field(ge=0.0, le=1.0, default=0.35)
    beta: float = Field(ge=0.0, le=0.5, default=0.18)


class PolicyMetrics(BaseModel):
    mode: str
    alpha: float
    exposure_gini: float
    catalog_coverage_pct: float
    vulnerable_impression_share_pct: float
    vulnerable_matches: int
    vulnerable_match_rate_per_pet: float
    overall_like_rate_pct: float


class SimulationResult(BaseModel):
    baseline: PolicyMetrics
    fair_ai: PolicyMetrics
    pareto_curve: list[PolicyMetrics]
    summary_text: str


class PortraitPetMatch(BaseModel):
    pet_id: str
    name: str
    species: SpeciesType
    age_months: int
    image_url: Optional[str] = None
    compatibility_pct: int
    risk_pct: int
    why_fit: str


class TastePortraitResponse(BaseModel):
    user_id: str
    swipes_count: int
    likes_count: int
    helps_count: int
    dislikes_count: int
    confidence_label: str
    archetype_title: str
    archetype_emoji: str
    narrative: str
    cat_affinity_pct: int
    dog_affinity_pct: int
    preferred_energy_label: str
    preferred_energy_pct: int
    preferred_size_label: str
    openness_pct: int
    openness_delta_pct: int
    vulnerable_like_share_pct: int
    likes_traits: list[str] = Field(default_factory=list)
    dislikes_traits: list[str] = Field(default_factory=list)
    top_matches: list[PortraitPetMatch] = Field(default_factory=list)


class CategoryCreate(BaseModel):
    name: str = Field(default="", max_length=40)
    target_amount: float = 0.0


class DonationCreate(BaseModel):
    pet_id: Optional[str] = None
    donor_name: str = Field(default="Анонимный друг", min_length=1, max_length=80)
    amount: float = Field(gt=0.0, le=100000.0)
    category: str = Field(default="Корм", min_length=2, max_length=40)
    comment: str = Field(default="", max_length=300)


class ExpenseCreate(BaseModel):
    pet_id: Optional[str] = None
    category: str = Field(default="Корм", min_length=2, max_length=40)
    title: str = Field(min_length=3, max_length=160)
    amount: float = Field(gt=0.0, le=100000.0)
    receipt_note: str = Field(default="", max_length=160)
