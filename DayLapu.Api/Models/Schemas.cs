using System.Text.Json.Serialization;

namespace DayLapu.Api.Models;

public sealed class Pet
{
    public string Id { get; set; } = "";
    public string Name { get; set; } = "";
    public string Species { get; set; } = "cat";
    public string Breed { get; set; } = "Метис";
    public int AgeMonths { get; set; } = 12;
    public string Size { get; set; } = "medium";
    public string Gender { get; set; } = "male";
    public string Color { get; set; } = "Рыжий";
    public bool IsDarkCoat { get; set; }
    public string HealthStatus { get; set; } = "healthy";
    public string SpecialNeedsNote { get; set; } = "";
    public bool Vaccinated { get; set; } = true;
    public bool Sterilized { get; set; } = true;
    public bool KidsOk { get; set; } = true;
    public bool OtherPetsOk { get; set; } = true;
    public bool ApartmentOk { get; set; } = true;
    public int EnergyLevel { get; set; } = 3;
    public int AloneHoursMax { get; set; } = 8;
    public int ExperienceNeeded { get; set; } = 1;
    public int DaysInShelter { get; set; } = 14;
    public int PhotoCount { get; set; } = 3;
    public string City { get; set; } = "Минск";
    public string ShelterName { get; set; } = "Приют «Доброе сердце»";
    public string CuratorContact { get; set; } = "@daylapu_minsk";
    public string Description { get; set; } = "";
    public string? ImageUrl { get; set; }
    public List<string> GalleryUrls { get; set; } = new();
    public Dictionary<string, string> AvatarPalette { get; set; } = new();
}

public sealed class UserProfile
{
    public string UserId { get; set; } = "demo_user";
    public string City { get; set; } = "Минск";
    public string PreferredSpecies { get; set; } = "any";
    public string Housing { get; set; } = "apartment";
    public bool HasKids { get; set; }
    public bool HasOtherPets { get; set; }
    public int HoursAway { get; set; } = 8;
    public int ActivityLevel { get; set; } = 3;
    public int ExperienceLevel { get; set; } = 2;
    public double Openness { get; set; } = 0.72;
    public string Bio { get; set; } =
        "Ищу спокойного или среднего по активности друга для квартиры в Минске. Готов заботиться и дать шанс взрослому или особенному питомцу.";

    public UserProfile Clone() => new()
    {
        UserId = UserId,
        City = City,
        PreferredSpecies = PreferredSpecies,
        Housing = Housing,
        HasKids = HasKids,
        HasOtherPets = HasOtherPets,
        HoursAway = HoursAway,
        ActivityLevel = ActivityLevel,
        ExperienceLevel = ExperienceLevel,
        Openness = Openness,
        Bio = Bio,
    };
}

public sealed class RecommendationScores
{
    public double Relevance { get; set; }
    public double OnlineDelta { get; set; }
    public double RiskScore { get; set; }
    public double OpennessBoost { get; set; }
    public double ExploreBoost { get; set; }
    public double FinalScore { get; set; }
    public bool IsVulnerable { get; set; }
    public bool IsQuotaSlot { get; set; }
}

public sealed class RecommendationItem
{
    public Pet Pet { get; set; } = new();
    public RecommendationScores Scores { get; set; } = new();
    public List<string> Reasons { get; set; } = new();
    public List<string> RiskFactors { get; set; } = new();
    public int Impressions { get; set; }
    public int Likes { get; set; }
    public int Helps { get; set; }
}

public sealed class RecommendationsResponse
{
    public string UserId { get; set; } = "demo_user";
    public string Mode { get; set; } = "fair";
    public double Alpha { get; set; }
    public double Beta { get; set; }
    public double OpennessEffective { get; set; }
    public int TotalCandidates { get; set; }
    public List<RecommendationItem> Items { get; set; } = new();
    public Dictionary<string, object> SessionStats { get; set; } = new();
    public List<string> TasteInsights { get; set; } = new();
}

public sealed class SwipeRequest
{
    public string UserId { get; set; } = "demo_user";
    public string PetId { get; set; } = "";
    public string Action { get; set; } = "like";
    public string Mode { get; set; } = "fair";
}

public sealed class ChatMessage
{
    public string Id { get; set; } = "";
    public string Sender { get; set; } = "adopter";
    public string SenderName { get; set; } = "";
    public string Text { get; set; } = "";
    public string Timestamp { get; set; } = "";
}

public sealed class ApplicationItem
{
    public string Id { get; set; } = "";
    public string UserId { get; set; } = "";
    public Pet Pet { get; set; } = new();
    public UserProfile AdopterProfile { get; set; } = new();
    public string Status { get; set; } = "pending";
    public double CompatibilityScore { get; set; }
    public double RiskScore { get; set; }
    public List<string> FitHighlights { get; set; } = new();
    public List<string> FitWarnings { get; set; } = new();
    public string OwnerFeedback { get; set; } = "";
    public string CreatedAt { get; set; } = "";
    public List<string> AdaptationChecklist { get; set; } = new();
    public List<ChatMessage> Messages { get; set; } = new();
}

public sealed class OwnerDecisionRequest
{
    public string Decision { get; set; } = "approve";
    public string Feedback { get; set; } = "";
}

public sealed class SendMessageRequest
{
    public string Sender { get; set; } = "adopter";
    public string Text { get; set; } = "";
}

public sealed class SwipeResponse
{
    public string Status { get; set; } = "ok";
    public string Action { get; set; } = "like";
    public Pet Pet { get; set; } = new();
    public bool Matched { get; set; }
    public string? ApplicationId { get; set; }
    public string? ApplicationStatus { get; set; }
    public string MatchMessage { get; set; } = "";
    public List<string> AdaptationChecklist { get; set; } = new();
    public double OpennessEffective { get; set; }
    public double OpennessChange { get; set; }
    public Dictionary<string, object> SessionStats { get; set; } = new();
    public List<string> TasteInsights { get; set; } = new();
}

public sealed class NewPetCreate
{
    public string Name { get; set; } = "";
    public string Species { get; set; } = "dog";
    public string Breed { get; set; } = "Метис";
    public int AgeMonths { get; set; } = 24;
    public string Size { get; set; } = "medium";
    public string Gender { get; set; } = "male";
    public string Color { get; set; } = "Чёрный";
    public bool IsDarkCoat { get; set; }
    public string HealthStatus { get; set; } = "healthy";
    public string SpecialNeedsNote { get; set; } = "";
    public bool Vaccinated { get; set; } = true;
    public bool Sterilized { get; set; } = true;
    public bool KidsOk { get; set; } = true;
    public bool OtherPetsOk { get; set; } = true;
    public bool ApartmentOk { get; set; } = true;
    public int EnergyLevel { get; set; } = 3;
    public int AloneHoursMax { get; set; } = 8;
    public int ExperienceNeeded { get; set; } = 1;
    public int DaysInShelter { get; set; } = 30;
    public int PhotoCount { get; set; } = 2;
    public string City { get; set; } = "Минск";
    public string ShelterName { get; set; } = "Волонтёрская передержка Минск";
    public string CuratorContact { get; set; } = "@volunteer_minsk";
    public string Description { get; set; } = "";
    public string? ImageUrl { get; set; }
    public List<string>? GalleryUrls { get; set; }
}

public sealed class PetUpdateRequest
{
    public string? Name { get; set; }
    public string? Breed { get; set; }
    public int? AgeMonths { get; set; }
    public string? HealthStatus { get; set; }
    public string? SpecialNeedsNote { get; set; }
    public string? City { get; set; }
    public string? ShelterName { get; set; }
    public string? Description { get; set; }
}

public sealed class RegisterRequest
{
    public string Name { get; set; } = "";
    public string Email { get; set; } = "";
    public string Password { get; set; } = "";
    public string Role { get; set; } = "user";
}

public sealed class LoginRequest
{
    public string Email { get; set; } = "";
    public string Password { get; set; } = "";
}

public sealed class AuthUserDto
{
    public string Id { get; set; } = "";
    public string Name { get; set; } = "";
    public string Email { get; set; } = "";
    public string Role { get; set; } = "user";
}

public sealed class TimelinePoint
{
    public string Date { get; set; } = "";
    public double Donated { get; set; }
    public double Spent { get; set; }
}

public sealed class PetAssistRequest
{
    public string Name { get; set; } = "Барсик";
    public string Species { get; set; } = "cat";
    public string Breed { get; set; } = "Метис";
    public int AgeMonths { get; set; } = 60;
    public string Size { get; set; } = "medium";
    public string Color { get; set; } = "Чёрный";
    public bool IsDarkCoat { get; set; } = true;
    public string HealthStatus { get; set; } = "healthy";
    public string SpecialNeedsNote { get; set; } = "";
    public bool Vaccinated { get; set; } = true;
    public bool Sterilized { get; set; } = true;
    public bool KidsOk { get; set; } = true;
    public bool OtherPetsOk { get; set; } = true;
    public bool ApartmentOk { get; set; } = true;
    public int EnergyLevel { get; set; } = 2;
    public int AloneHoursMax { get; set; } = 9;
    public int DaysInShelter { get; set; } = 120;
    public int PhotoCount { get; set; } = 2;
    public string RawNotes { get; set; } = "";
}

public sealed class PetAssistResponse
{
    public double RiskScore { get; set; }
    public string RiskLevel { get; set; } = "medium";
    public List<string> RiskFactors { get; set; } = new();
    public string GeneratedDescription { get; set; } = "";
    public List<string> RecommendedTags { get; set; } = new();
}

public sealed class SimulationRequest
{
    public int NUsers { get; set; } = 300;
    public int SwipesPerUser { get; set; } = 7;
    public double Alpha { get; set; } = 0.35;
    public double Beta { get; set; } = 0.18;
}

public sealed class PolicyMetrics
{
    public string Mode { get; set; } = "fair";
    public double Alpha { get; set; }
    public double ExposureGini { get; set; }
    public double CatalogCoveragePct { get; set; }
    public double VulnerableImpressionSharePct { get; set; }
    public int VulnerableMatches { get; set; }
    public double VulnerableMatchRatePerPet { get; set; }
    public double OverallLikeRatePct { get; set; }
}

public sealed class SimulationResult
{
    public PolicyMetrics Baseline { get; set; } = new();
    public PolicyMetrics FairAi { get; set; } = new();
    public List<PolicyMetrics> ParetoCurve { get; set; } = new();
    public string SummaryText { get; set; } = "";
}

public sealed class PortraitPetMatch
{
    public string PetId { get; set; } = "";
    public string Name { get; set; } = "";
    public string Species { get; set; } = "cat";
    public int AgeMonths { get; set; }
    public string? ImageUrl { get; set; }
    public int CompatibilityPct { get; set; }
    public int RiskPct { get; set; }
    public string WhyFit { get; set; } = "";
}

public sealed class TastePortraitResponse
{
    public string UserId { get; set; } = "demo_user";
    public int SwipesCount { get; set; }
    public int LikesCount { get; set; }
    public int HelpsCount { get; set; }
    public int DislikesCount { get; set; }
    public string ConfidenceLabel { get; set; } = "По анкете";
    public string ArchetypeTitle { get; set; } = "";
    public string ArchetypeEmoji { get; set; } = "🐾";
    public string Narrative { get; set; } = "";
    public int CatAffinityPct { get; set; } = 50;
    public int DogAffinityPct { get; set; } = 50;
    public string PreferredEnergyLabel { get; set; } = "Умеренный";
    public int PreferredEnergyPct { get; set; } = 50;
    public string PreferredSizeLabel { get; set; } = "Средний";
    public int OpennessPct { get; set; } = 72;
    public int OpennessDeltaPct { get; set; }
    public int VulnerableLikeSharePct { get; set; }
    public List<string> LikesTraits { get; set; } = new();
    public List<string> DislikesTraits { get; set; } = new();
    public List<PortraitPetMatch> TopMatches { get; set; } = new();
}

public sealed class DonationCreate
{
    public string? PetId { get; set; }
    public string DonorName { get; set; } = "Анонимный друг";
    public double Amount { get; set; }
    public string Category { get; set; } = "Корм";
    public string Comment { get; set; } = "";
}

public sealed class DonationItem
{
    public string Id { get; set; } = "";
    public string? PetId { get; set; }
    public string PetName { get; set; } = "";
    public string DonorName { get; set; } = "";
    public string? UserId { get; set; }
    public double Amount { get; set; }
    public string Currency { get; set; } = "BYN";
    public string Category { get; set; } = "Корм";
    public string Comment { get; set; } = "";
    public string CreatedAt { get; set; } = "";
}

public sealed class ExpenseCreate
{
    public string? PetId { get; set; }
    public string Category { get; set; } = "Корм";
    public string Title { get; set; } = "";
    public double Amount { get; set; }
    public string ReceiptNote { get; set; } = "";
}

public sealed class ExpenseItem
{
    public string Id { get; set; } = "";
    public string? PetId { get; set; }
    public string PetName { get; set; } = "";
    public string Category { get; set; } = "Корм";
    public string Title { get; set; } = "";
    public double Amount { get; set; }
    public string Currency { get; set; } = "BYN";
    public string ReceiptNote { get; set; } = "";
    public string? CreatedBy { get; set; }
    public string SpentAt { get; set; } = "";
}

public sealed class CategoryCreate
{
    public string Name { get; set; } = "";
    public double TargetAmount { get; set; }
}

public sealed class CategorySummary
{
    public string Category { get; set; } = "";
    public double Donated { get; set; }
    public double Spent { get; set; }
    public double Balance { get; set; }
    public double TargetAmount { get; set; }
}

public sealed class PlatformTotals
{
    public int PetsCount { get; set; }
    public int VulnerableCount { get; set; }
    public int MatchedCount { get; set; }
    public int PendingCount { get; set; }
    public int TotalHelps { get; set; }
}

public sealed class CharityViewer
{
    public string Id { get; set; } = "";
    public string Role { get; set; } = "guest";
}

public sealed class CharitySummary
{
    public string Currency { get; set; } = "BYN";
    public string Scope { get; set; } = "owner";
    public CharityViewer Viewer { get; set; } = new();
    public double TotalDonated { get; set; }
    public double TotalSpent { get; set; }
    public double Balance { get; set; }
    public int DonationsCount { get; set; }
    public int ExpensesCount { get; set; }
    public List<CategorySummary> ByCategory { get; set; } = new();
    public List<DonationItem> RecentDonations { get; set; } = new();
    public List<ExpenseItem> RecentExpenses { get; set; } = new();
    public List<TimelinePoint> Timeline { get; set; } = new();
    public PlatformTotals PlatformTotals { get; set; } = new();
}
