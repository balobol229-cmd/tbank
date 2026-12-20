using DayLapu.Api.Models;

namespace DayLapu.Api.Services;

internal sealed class UserSessionState
{
    public UserProfile Profile { get; set; } = new();
    public HashSet<string> SwipedIds { get; } = new();
    public List<string> LikedIds { get; } = new();
    public List<string> DislikedIds { get; } = new();
    public List<string> HelpedIds { get; } = new();
    public double[]? PosStructVec { get; set; }
    public double[]? NegStructVec { get; set; }
    public double OpennessDelta { get; set; }
    public int VulnerableImpressionsSeen { get; set; }
    public int VulnerableLikes { get; set; }
}

public sealed class PetStats
{
    public int Impressions { get; set; }
    public int Likes { get; set; }
    public int Helps { get; set; }
}

public sealed class FairPetRecommender
{
    private readonly object _sync = new();
    private readonly DatabaseService _db;
    public AdoptionRiskModel RiskModel { get; }

    private readonly List<Pet> _pets;
    private readonly Dictionary<string, Pet> _petsById;
    private readonly Dictionary<string, PetStats> _petStats;
    private readonly Dictionary<string, double> _petRisks;
    private readonly Dictionary<string, double[]> _petStructVecs;
    private readonly Dictionary<string, Dictionary<string, double>> _petTextVecs;

    private readonly Dictionary<string, UserSessionState> _sessions = new();
    private readonly Dictionary<string, ApplicationItem> _applications = new();
    private readonly List<string> _applicationOrder = new();
    private int _appSeq;

    public FairPetRecommender(DatabaseService db, AdoptionRiskModel riskModel)
    {
        _db = db;
        RiskModel = riskModel;
        _pets = _db.LoadPets();
        _petsById = _pets.ToDictionary(p => p.Id);
        _petStats = _pets.ToDictionary(p => p.Id, p => new PetStats
        {
            Impressions = InitialImpressions(p),
            Likes = InitialLikes(p),
            Helps = 0,
        });
        _petRisks = _pets.ToDictionary(p => p.Id, p => RiskModel.PredictRisk(p));
        _petStructVecs = _pets.ToDictionary(p => p.Id, BuildPetStructVec);
        _petTextVecs = _pets.ToDictionary(p => p.Id, p => BuildTrigramVec(PetDocText(p)));

        _sessions["demo_user"] = new UserSessionState { Profile = new UserProfile { UserId = "demo_user" } };
        foreach (var (uid, prof) in _db.LoadProfiles())
        {
            _sessions[uid] = new UserSessionState { Profile = prof };
        }
        foreach (var (uid, session) in _sessions)
        {
            foreach (var (petId, act) in _db.LoadSwipes(uid))
            {
                session.SwipedIds.Add(petId);
                if (act == "like") session.LikedIds.Add(petId);
                else if (act == "help")
                {
                    session.HelpedIds.Add(petId);
                    if (_petStats.TryGetValue(petId, out var st)) st.Helps++;
                }
                else session.DislikedIds.Add(petId);
            }
        }

        var loadedApps = _db.LoadApplications();
        foreach (var a in loadedApps)
        {
            _applications[a.Id] = a;
            _applicationOrder.Insert(0, a.Id);
        }
        _appSeq = loadedApps.Count;
    }

    public int PetsCount { get { lock (_sync) return _pets.Count; } }

    public List<Pet> GetPetsSnapshot() { lock (_sync) return _pets.ToList(); }

    public double GetPetRisk(string petId) { lock (_sync) return _petRisks.GetValueOrDefault(petId, 0.5); }

    public Pet? GetPetById(string petId) { lock (_sync) return _petsById.GetValueOrDefault(petId); }

    public void IncrementPetHelps(string petId)
    {
        lock (_sync)
        {
            if (_petStats.TryGetValue(petId, out var st)) st.Helps++;
        }
    }

    private static int InitialImpressions(Pet pet)
    {
        if (pet.AgeMonths <= 6 && pet.HealthStatus == "healthy") return 45 + pet.PhotoCount * 4;
        if (pet.HealthStatus != "healthy" || pet.AgeMonths >= 60) return Math.Max(2, 10 - pet.PhotoCount);
        return 12 + pet.PhotoCount * 2;
    }

    private static int InitialLikes(Pet pet)
    {
        if (pet.AgeMonths <= 6 && pet.HealthStatus == "healthy") return 18 + pet.PhotoCount * 2;
        if (pet.HealthStatus != "healthy" || pet.AgeMonths >= 60) return 1;
        return 4;
    }

    private static bool IsVulnerable(Pet pet, double risk) =>
        risk >= 0.55 || pet.AgeMonths >= 48 || pet.HealthStatus != "healthy";

    private static string PetDocText(Pet pet)
    {
        var sp = pet.Species == "dog" ? "собака пёс щенок" : "кошка кот котёнок";
        var health = pet.HealthStatus switch
        {
            "minor_needs" => "лёгкий уход забота",
            "special_needs" => "особенный бережный уход спокойный",
            _ => "здоров активный",
        };
        return $"{pet.Name} {sp} {pet.Breed} {pet.Color} {pet.City} {health} {pet.SpecialNeedsNote} {pet.Description}".ToLowerInvariant();
    }

    private static double[] BuildPetStructVec(Pet pet)
    {
        var sizeNum = pet.Size switch { "small" => 1.0, "large" => 3.0, _ => 2.0 };
        return
        [
            pet.Species == "cat" ? 1.0 : 0.0,
            pet.Species == "dog" ? 1.0 : 0.0,
            (pet.EnergyLevel - 1) / 4.0,
            Math.Clamp((pet.AloneHoursMax - 2) / 10.0, 0.0, 1.0),
            pet.ApartmentOk ? 1.0 : 0.0,
            pet.KidsOk ? 1.0 : 0.0,
            pet.OtherPetsOk ? 1.0 : 0.0,
            1.0 - (pet.ExperienceNeeded - 1) / 2.0,
            (sizeNum - 1.0) / 2.0,
        ];
    }

    private static Dictionary<string, double> BuildTrigramVec(string text)
    {
        var clean = $" {text.ToLowerInvariant().Trim()} ";
        var counts = new Dictionary<string, double>();
        for (int i = 0; i <= clean.Length - 3; i++)
        {
            var g = clean.Substring(i, 3);
            counts[g] = counts.GetValueOrDefault(g) + 1.0;
        }
        var norm = Math.Sqrt(counts.Values.Sum(v => v * v));
        if (norm > 1e-9)
        {
            foreach (var k in counts.Keys.ToList())
                counts[k] /= norm;
        }
        return counts;
    }

    private static double CosineDict(Dictionary<string, double> a, Dictionary<string, double> b)
    {
        if (a.Count == 0 || b.Count == 0) return 0.0;
        double dot = 0.0;
        foreach (var (k, v) in a)
        {
            if (b.TryGetValue(k, out var bv)) dot += v * bv;
        }
        return Math.Clamp(dot, 0.0, 1.0);
    }

    private static double CosineVec(double[]? a, double[]? b)
    {
        if (a is null || b is null || a.Length != b.Length) return 0.0;
        double dot = 0, na = 0, nb = 0;
        for (int i = 0; i < a.Length; i++)
        {
            dot += a[i] * b[i];
            na += a[i] * a[i];
            nb += b[i] * b[i];
        }
        var denom = Math.Sqrt(na) * Math.Sqrt(nb);
        return denom < 1e-9 ? 0.0 : Math.Clamp(dot / denom, -1.0, 1.0);
    }

    private static double[] BlendVec(double[]? oldVec, double[] newVec, double keepWeight)
    {
        if (oldVec is null) return (double[])newVec.Clone();
        var res = new double[newVec.Length];
        for (int i = 0; i < newVec.Length; i++)
            res[i] = keepWeight * oldVec[i] + (1.0 - keepWeight) * newVec[i];
        return res;
    }

    private UserSessionState GetOrCreateSessionLocked(string userId)
    {
        if (!_sessions.TryGetValue(userId, out var session))
        {
            session = new UserSessionState { Profile = new UserProfile { UserId = userId } };
            if (userId.StartsWith("usr_", StringComparison.Ordinal))
                _db.SaveProfile(session.Profile);
            _sessions[userId] = session;
        }
        return session;
    }

    public UserProfile GetProfile(string userId)
    {
        lock (_sync) return GetOrCreateSessionLocked(userId).Profile.Clone();
    }

    public UserProfile UpdateProfile(string userId, UserProfile profile)
    {
        lock (_sync)
        {
            var session = GetOrCreateSessionLocked(userId);
            profile.UserId = userId;
            session.Profile = profile.Clone();
            _db.SaveProfile(session.Profile);
            return session.Profile.Clone();
        }
    }

    public UserProfile ResetSession(string userId)
    {
        lock (_sync)
        {
            var old = GetOrCreateSessionLocked(userId);
            var fresh = new UserSessionState { Profile = old.Profile.Clone() };
            _sessions[userId] = fresh;
            _db.ClearSwipes(userId);
            var toRemove = _applications.Values.Where(a => a.UserId == userId).Select(a => a.Id).ToList();
            foreach (var id in toRemove) _applications.Remove(id);
            _applicationOrder.RemoveAll(id => !_applications.ContainsKey(id));
            return fresh.Profile.Clone();
        }
    }

    private static bool PassesHardFilters(UserProfile user, Pet pet, HashSet<string> swiped)
    {
        if (swiped.Contains(pet.Id)) return false;
        if (user.PreferredSpecies != "any" && pet.Species != user.PreferredSpecies) return false;
        if (!string.IsNullOrWhiteSpace(user.City) && user.City != "Любой" && !string.Equals(pet.City, user.City, StringComparison.OrdinalIgnoreCase))
            return false;
        if (user.Housing == "apartment" && !pet.ApartmentOk) return false;
        if (user.HasKids && !pet.KidsOk) return false;
        if (user.HasOtherPets && !pet.OtherPetsOk) return false;
        return true;
    }

    private (double Relevance, double OnlineDelta) ComputeRelevance(UserSessionState session, Pet pet, Dictionary<string, double> userBioVec)
    {
        var user = session.Profile;
        var energyScore = 1.0 - Math.Abs(user.ActivityLevel - pet.EnergyLevel) / 4.0;
        var aloneScore = user.HoursAway <= pet.AloneHoursMax
            ? 1.0
            : Math.Max(0.2, 1.0 - (user.HoursAway - pet.AloneHoursMax) * 0.18);
        var expScore = user.ExperienceLevel >= pet.ExperienceNeeded
            ? 1.0
            : Math.Max(0.45, 1.0 - (pet.ExperienceNeeded - user.ExperienceLevel) * 0.25);
        var textSim = CosineDict(userBioVec, _petTextVecs[pet.Id]);
        var baseRel = 0.38 * energyScore + 0.30 * aloneScore + 0.17 * expScore + 0.15 * Math.Min(1.0, textSim * 2.2);

        double onlineDelta = 0.0;
        var pVec = _petStructVecs[pet.Id];
        if (session.PosStructVec is not null)
            onlineDelta += 0.18 * (CosineVec(session.PosStructVec, pVec) - 0.65);
        if (session.NegStructVec is not null)
            onlineDelta -= 0.16 * Math.Max(0.0, CosineVec(session.NegStructVec, pVec) - 0.55);

        onlineDelta = Math.Clamp(onlineDelta, -0.25, 0.25);
        var rel = Math.Clamp(baseRel + onlineDelta, 0.08, 0.99);
        return (Math.Round(rel, 4), Math.Round(onlineDelta, 4));
    }

    private static double EffectiveOpenness(UserSessionState session) =>
        Math.Round(Math.Clamp(session.Profile.Openness + session.OpennessDelta, 0.05, 1.0), 3);

    private Dictionary<string, object> BuildSessionStatsLocked(UserSessionState session)
    {
        var userApps = _applications.Values.Where(a => a.UserId == session.Profile.UserId).ToList();
        return new Dictionary<string, object>
        {
            ["swipes_count"] = session.SwipedIds.Count,
            ["likes_count"] = userApps.Count(a => a.Status == "matched"),
            ["pending_count"] = userApps.Count(a => a.Status == "pending"),
            ["helps_count"] = session.HelpedIds.Count,
            ["vulnerable_impressions_seen"] = session.VulnerableImpressionsSeen,
            ["vulnerable_likes"] = session.VulnerableLikes,
            ["openness_effective"] = EffectiveOpenness(session),
        };
    }

    private List<string> BuildTasteInsightsLocked(UserSessionState session)
    {
        var insights = new List<string>();
        if (session.SwipedIds.Count == 0) return insights;

        var likedPets = session.LikedIds.Select(id => _petsById.GetValueOrDefault(id)).Where(p => p is not null).Cast<Pet>().ToList();
        if (likedPets.Count > 0)
        {
            var avgEn = likedPets.Average(p => p.EnergyLevel);
            insights.Add(avgEn <= 2.3 ? "Тяготеете к спокойным питомцам" : (avgEn >= 3.7 ? "Нравятся активные компаньоны" : "Комфортен умеренный темперамент"));
            var cats = likedPets.Count(p => p.Species == "cat");
            var dogs = likedPets.Count(p => p.Species == "dog");
            if (cats > dogs) insights.Add("Чаще откликаетесь на кошек");
            else if (dogs > cats) insights.Add("Чаще откликаетесь на собак");
        }
        if (session.OpennessDelta > 0.03) insights.Add("Открытость ко «Второму шансу» выросла");
        return insights.Take(3).ToList();
    }

    private static List<string> BuildReasons(UserProfile user, Pet pet, double risk, bool isQuota)
    {
        var reasons = new List<string>();
        if (Math.Abs(user.ActivityLevel - pet.EnergyLevel) <= 1)
            reasons.Add("Совпадает по темпераменту");
        if (user.HoursAway <= pet.AloneHoursMax)
            reasons.Add($"Комфортно ждёт до {pet.AloneHoursMax} ч");
        if (user.Housing == "apartment" && pet.ApartmentOk)
            reasons.Add("Подходит для квартиры");
        if (isQuota || risk >= 0.55)
            reasons.Add("Слот «Второй шанс»");
        return reasons.Take(3).ToList();
    }

    private static (List<string> Highlights, List<string> Warnings) EvaluateAdopterFit(UserProfile user, Pet pet)
    {
        var highlights = new List<string>();
        var warnings = new List<string>();

        if (user.Housing == "house" || pet.ApartmentOk) highlights.Add("Жильё подходит для питомца");
        else warnings.Add("Питомцу желателен частный дом");

        if (user.HoursAway <= pet.AloneHoursMax) highlights.Add($"График подходит (дома нет ~{user.HoursAway} ч, питомец ждёт до {pet.AloneHoursMax} ч)");
        else warnings.Add($"Долгое отсутствие ({user.HoursAway} ч > {pet.AloneHoursMax} ч)");

        if (user.ExperienceLevel >= pet.ExperienceNeeded) highlights.Add("Достаточный опыт с животными");
        else warnings.Add("Питомцу желателен более опытный владелец");

        if (user.Openness >= 0.6 && (pet.HealthStatus != "healthy" || pet.AgeMonths >= 48))
            highlights.Add("Высокая готовность к взрослому / особенному питомцу");

        return (highlights, warnings);
    }

    private static List<string> AdaptationChecklist(Pet pet)
    {
        var tips = new List<string>
        {
            $"Подготовьте спокойное место, миски и привычный корм для {pet.Name}.",
            "В первые 3–5 дней дайте питомцу освоиться без шумных гостей.",
        };
        if (pet.HealthStatus != "healthy" && !string.IsNullOrWhiteSpace(pet.SpecialNeedsNote))
            tips.Add($"Учтите особенность ухода: {pet.SpecialNeedsNote}.");
        if (pet.Species == "dog")
            tips.Add("Используйте надёжную шлейку и адресник на первых прогулках.");
        else
            tips.Add("Проверьте сетки «антикошка» на окнах и поставьте лоток в тихом месте.");
        return tips;
    }

    public RecommendationsResponse Recommend(string userId, string mode, double alpha, double beta, int limit)
    {
        lock (_sync)
        {
            var session = GetOrCreateSessionLocked(userId);
            var user = session.Profile;
            var openness = EffectiveOpenness(session);
            var bioVec = BuildTrigramVec(string.IsNullOrWhiteSpace(user.Bio) ? "дом друг" : user.Bio);

            var candidates = _pets.Where(p => PassesHardFilters(user, p, session.SwipedIds)).ToList();
            if (candidates.Count == 0)
            {
                candidates = _pets.Where(p => !session.SwipedIds.Contains(p.Id)).ToList();
            }

            var totalImpressions = Math.Max(1.0, _petStats.Values.Sum(s => s.Impressions));
            var scored = new List<(Pet Pet, RecommendationScores Scores, PetStats Stats)>();

            foreach (var p in candidates)
            {
                var st = _petStats[p.Id];
                var risk = _petRisks[p.Id];
                var vuln = IsVulnerable(p, risk);
                var (rel, onlineDelta) = ComputeRelevance(session, p, bioVec);

                double openBoost = 0.0;
                double expBoost = 0.0;
                double finalScore;

                if (mode == "baseline")
                {
                    var popBias = (p.AgeMonths <= 6 && p.HealthStatus == "healthy" ? 0.22 : 0.0)
                        + 0.02 * Math.Min(p.PhotoCount, 6)
                        + 0.18 * (st.Likes / (double)Math.Max(st.Impressions, 1));
                    finalScore = rel + popBias;
                }
                else
                {
                    var ucb = Math.Min(1.0, Math.Sqrt(Math.Log(totalImpressions + 2.0) / (st.Impressions + 1.0)));
                    openBoost = Math.Round(0.55 * alpha * risk * openness, 4);
                    expBoost = Math.Round(beta * ucb, 4);
                    finalScore = rel + openBoost + expBoost;
                }

                scored.Add((p, new RecommendationScores
                {
                    Relevance = rel,
                    OnlineDelta = onlineDelta,
                    RiskScore = risk,
                    OpennessBoost = openBoost,
                    ExploreBoost = expBoost,
                    FinalScore = Math.Round(finalScore, 4),
                    IsVulnerable = vuln,
                    IsQuotaSlot = false,
                }, st));
            }

            var ordered = scored.OrderByDescending(x => x.Scores.FinalScore).ToList();
            List<(Pet Pet, RecommendationScores Scores, PetStats Stats)> finalList;

            if (mode == "fair" && ordered.Count > 2)
            {
                var vulnPool = ordered.Where(x => x.Scores.IsVulnerable).OrderByDescending(x => x.Scores.Relevance + x.Scores.ExploreBoost).ToList();
                var used = new HashSet<string>();
                finalList = new List<(Pet, RecommendationScores, PetStats)>();
                int vi = 0, oi = 0;

                for (int pos = 0; pos < Math.Min(limit, ordered.Count); pos++)
                {
                    (Pet Pet, RecommendationScores Scores, PetStats Stats)? pick = null;
                    if (pos % 4 == 1 && vi < vulnPool.Count)
                    {
                        while (vi < vulnPool.Count)
                        {
                            var cand = vulnPool[vi++];
                            if (!used.Contains(cand.Pet.Id))
                            {
                                cand.Scores.IsQuotaSlot = true;
                                pick = cand;
                                break;
                            }
                        }
                    }
                    if (pick is null)
                    {
                        while (oi < ordered.Count)
                        {
                            var cand = ordered[oi++];
                            if (!used.Contains(cand.Pet.Id)) { pick = cand; break; }
                        }
                    }
                    if (pick.HasValue)
                    {
                        used.Add(pick.Value.Pet.Id);
                        finalList.Add(pick.Value);
                    }
                }
            }
            else
            {
                finalList = ordered.Take(limit).ToList();
            }

            var items = finalList.Select(x => new RecommendationItem
            {
                Pet = x.Pet,
                Scores = x.Scores,
                Reasons = BuildReasons(user, x.Pet, x.Scores.RiskScore, x.Scores.IsQuotaSlot),
                RiskFactors = RiskModel.ExplainRisk(x.Pet),
                Impressions = x.Stats.Impressions,
                Likes = x.Stats.Likes,
                Helps = x.Stats.Helps,
            }).ToList();

            return new RecommendationsResponse
            {
                UserId = userId,
                Mode = mode,
                Alpha = alpha,
                Beta = beta,
                OpennessEffective = openness,
                TotalCandidates = candidates.Count,
                Items = items,
                SessionStats = BuildSessionStatsLocked(session),
                TasteInsights = BuildTasteInsightsLocked(session),
            };
        }
    }

    public SwipeResponse RecordSwipe(string userId, string petId, string action)
    {
        lock (_sync)
        {
            if (!_petsById.TryGetValue(petId, out var pet))
                throw new KeyNotFoundException($"Питомец '{petId}' не найден");

            var session = GetOrCreateSessionLocked(userId);
            var st = _petStats[petId];
            var prevOpenness = EffectiveOpenness(session);
            var risk = _petRisks[petId];
            var vuln = IsVulnerable(pet, risk);

            st.Impressions++;
            if (vuln) session.VulnerableImpressionsSeen++;
            session.SwipedIds.Add(petId);

            var pVec = _petStructVecs[petId];
            string? appId = null;
            string? appStatus = null;
            string matchMessage = "";
            List<string> checklist = [];

            if (action == "like")
            {
                st.Likes++;
                session.LikedIds.Add(petId);
                session.PosStructVec = BlendVec(session.PosStructVec, pVec, 0.68);
                if (vuln)
                {
                    session.VulnerableLikes++;
                    session.OpennessDelta = Math.Min(0.25, session.OpennessDelta + 0.06);
                }

                var bioVec = BuildTrigramVec(string.IsNullOrWhiteSpace(session.Profile.Bio) ? "дом друг" : session.Profile.Bio);
                var (rel, _) = ComputeRelevance(session, pet, bioVec);
                var (highlights, warnings) = EvaluateAdopterFit(session.Profile, pet);
                checklist = AdaptationChecklist(pet);

                _appSeq++;
                appId = $"app_{_appSeq:D4}";
                appStatus = "pending";
                var appItem = new ApplicationItem
                {
                    Id = appId,
                    UserId = userId,
                    Pet = pet,
                    AdopterProfile = session.Profile.Clone(),
                    Status = "pending",
                    CompatibilityScore = rel,
                    RiskScore = risk,
                    FitHighlights = highlights,
                    FitWarnings = warnings,
                    OwnerFeedback = "",
                    CreatedAt = DateTime.Now.ToString("HH:mm"),
                    AdaptationChecklist = checklist,
                    Messages = [],
                };
                _applications[appId] = appItem;
                _applicationOrder.Insert(0, appId);
                _db.SaveApplication(appItem);

                matchMessage = $"Отклик отправлен в «{pet.ShelterName}»! Если хозяин/куратор выберет вашу анкету — откроется чат.";
            }
            else if (action == "help")
            {
                st.Helps++;
                session.HelpedIds.Add(petId);
                session.PosStructVec = BlendVec(session.PosStructVec, pVec, 0.85);
                if (vuln) session.OpennessDelta = Math.Min(0.25, session.OpennessDelta + 0.03);
                matchMessage = $"Спасибо! Помощь для {pet.Name} (репост / поддержка кормом) учтена и повысила доверие к анкете.";
            }
            else
            {
                session.DislikedIds.Add(petId);
                session.NegStructVec = BlendVec(session.NegStructVec, pVec, 0.68);
                if (vuln) session.OpennessDelta = Math.Max(-0.25, session.OpennessDelta - 0.04);
            }

            _db.SaveSwipe(userId, petId, action);
            var newOpenness = EffectiveOpenness(session);

            return new SwipeResponse
            {
                Status = "ok",
                Action = action,
                Pet = pet,
                Matched = false,
                ApplicationId = appId,
                ApplicationStatus = appStatus,
                MatchMessage = matchMessage,
                AdaptationChecklist = checklist,
                OpennessEffective = newOpenness,
                OpennessChange = Math.Round(newOpenness - prevOpenness, 3),
                SessionStats = BuildSessionStatsLocked(session),
                TasteInsights = BuildTasteInsightsLocked(session),
            };
        }
    }

    public Pet AddPet(NewPetCreate payload)
    {
        lock (_sync)
        {
            var newId = $"pet_custom_{_pets.Count + 1:D2}_{DateTimeOffset.UtcNow.ToUnixTimeSeconds() % 10000}";
            var coat = payload.IsDarkCoat ? "#262930" : "#c9854b";
            var gallery = (payload.GalleryUrls ?? [])
                .Where(u => !string.IsNullOrWhiteSpace(u))
                .Take(6)
                .ToList();
            var mainImg = !string.IsNullOrWhiteSpace(payload.ImageUrl)
                ? payload.ImageUrl
                : (gallery.Count > 0 ? gallery[0] : null);
            if (gallery.Count == 0 && !string.IsNullOrEmpty(mainImg))
                gallery.Add(mainImg);

            var pet = new Pet
            {
                Id = newId,
                Name = payload.Name.Trim(),
                Species = payload.Species,
                Breed = string.IsNullOrWhiteSpace(payload.Breed) ? "Метис" : payload.Breed.Trim(),
                AgeMonths = payload.AgeMonths,
                Size = payload.Size,
                Gender = payload.Gender,
                Color = string.IsNullOrWhiteSpace(payload.Color) ? "Смешанный" : payload.Color.Trim(),
                IsDarkCoat = payload.IsDarkCoat,
                HealthStatus = payload.HealthStatus,
                SpecialNeedsNote = payload.SpecialNeedsNote.Trim(),
                Vaccinated = payload.Vaccinated,
                Sterilized = payload.Sterilized,
                KidsOk = payload.KidsOk,
                OtherPetsOk = payload.OtherPetsOk,
                ApartmentOk = payload.ApartmentOk,
                EnergyLevel = payload.EnergyLevel,
                AloneHoursMax = payload.AloneHoursMax,
                ExperienceNeeded = payload.ExperienceNeeded,
                DaysInShelter = payload.DaysInShelter,
                PhotoCount = Math.Max(payload.PhotoCount, gallery.Count),
                City = string.IsNullOrWhiteSpace(payload.City) ? "Минск" : payload.City.Trim(),
                ShelterName = string.IsNullOrWhiteSpace(payload.ShelterName) ? "Волонтёрская передержка Минск" : payload.ShelterName.Trim(),
                CuratorContact = string.IsNullOrWhiteSpace(payload.CuratorContact) ? "@volunteer_minsk" : payload.CuratorContact.Trim(),
                Description = payload.Description.Trim(),
                ImageUrl = mainImg,
                GalleryUrls = gallery,
                AvatarPalette = new Dictionary<string, string>
                {
                    ["bg"] = "#eef5f0",
                    ["coat"] = coat,
                    ["accent"] = "#2a9d8f",
                    ["trait"] = payload.HealthStatus != "healthy" ? "scarf" : "collar",
                },
            };

            _pets.Insert(0, pet);
            _petsById[pet.Id] = pet;
            _petStats[pet.Id] = new PetStats();
            _petRisks[pet.Id] = RiskModel.PredictRisk(pet);
            _petStructVecs[pet.Id] = BuildPetStructVec(pet);
            _petTextVecs[pet.Id] = BuildTrigramVec(PetDocText(pet));
            _db.SavePet(pet);
            return pet;
        }
    }

    public Pet UpdatePet(string petId, PetUpdateRequest req)
    {
        lock (_sync)
        {
            if (!_petsById.TryGetValue(petId, out var pet))
                throw new KeyNotFoundException($"Питомец '{petId}' не найден");

            if (!string.IsNullOrWhiteSpace(req.Name)) pet.Name = req.Name.Trim();
            if (!string.IsNullOrWhiteSpace(req.Breed)) pet.Breed = req.Breed.Trim();
            if (req.AgeMonths is >= 1 and <= 240) pet.AgeMonths = req.AgeMonths.Value;
            if (req.HealthStatus is "healthy" or "minor_needs" or "special_needs") pet.HealthStatus = req.HealthStatus;
            if (req.SpecialNeedsNote is not null) pet.SpecialNeedsNote = req.SpecialNeedsNote.Trim();
            if (!string.IsNullOrWhiteSpace(req.City)) pet.City = req.City.Trim();
            if (!string.IsNullOrWhiteSpace(req.ShelterName)) pet.ShelterName = req.ShelterName.Trim();
            if (!string.IsNullOrWhiteSpace(req.Description) && req.Description.Trim().Length >= 5)
                pet.Description = req.Description.Trim();

            _petRisks[pet.Id] = RiskModel.PredictRisk(pet);
            _petStructVecs[pet.Id] = BuildPetStructVec(pet);
            _petTextVecs[pet.Id] = BuildTrigramVec(PetDocText(pet));
            _db.UpdatePet(pet);
            return pet;
        }
    }

    public void DeletePet(string petId)
    {
        lock (_sync)
        {
            if (!_petsById.TryGetValue(petId, out var pet))
                throw new KeyNotFoundException($"Питомец '{petId}' не найден");

            _pets.Remove(pet);
            _petsById.Remove(petId);
            _petStats.Remove(petId);
            _petRisks.Remove(petId);
            _petStructVecs.Remove(petId);
            _petTextVecs.Remove(petId);
            _db.DeletePet(petId);
        }
    }

    public PetAssistResponse AssistNewPet(PetAssistRequest req)
    {
        var temp = new Pet
        {
            Id = "temp",
            Name = req.Name,
            Species = req.Species,
            Breed = req.Breed,
            AgeMonths = req.AgeMonths,
            Size = req.Size,
            Color = req.Color,
            IsDarkCoat = req.IsDarkCoat,
            HealthStatus = req.HealthStatus,
            SpecialNeedsNote = req.SpecialNeedsNote,
            Vaccinated = req.Vaccinated,
            Sterilized = req.Sterilized,
            KidsOk = req.KidsOk,
            OtherPetsOk = req.OtherPetsOk,
            ApartmentOk = req.ApartmentOk,
            EnergyLevel = req.EnergyLevel,
            AloneHoursMax = req.AloneHoursMax,
            DaysInShelter = req.DaysInShelter,
            PhotoCount = req.PhotoCount,
            Description = req.RawNotes,
        };

        var risk = RiskModel.PredictRisk(temp);
        var level = risk >= 0.65 ? "high" : (risk >= 0.40 ? "medium" : "low");
        var factors = RiskModel.ExplainRisk(temp);

        var spWord = req.Species == "dog" ? "пёс" : "котик";
        var temper = req.EnergyLevel <= 2 ? "спокойный и ласковый" : (req.EnergyLevel >= 4 ? "энергичный и игривый" : "дружелюбный и уравновешенный");
        var extra = string.IsNullOrWhiteSpace(req.SpecialNeedsNote) ? "" : $" Особенность: {req.SpecialNeedsNote.Trim()}.";
        var notes = string.IsNullOrWhiteSpace(req.RawNotes) ? "" : $" {req.RawNotes.Trim()}";
        var desc = $"{req.Name} — {temper} {spWord} ({req.Breed.ToLowerInvariant()}), отлично {(req.ApartmentOk ? "подходит для квартиры" : "чувствует себя в частном доме")} и спокойно ждёт дома до {req.AloneHoursMax} часов.{extra}{notes}";

        var tags = new List<string>();
        if (req.ApartmentOk) tags.Add("Для квартиры");
        if (req.KidsOk) tags.Add("Ладит с детьми");
        if (req.OtherPetsOk) tags.Add("Дружелюбен к питомцам");
        if (req.Vaccinated) tags.Add("Привит");
        if (risk >= 0.55) tags.Add("Приоритет «Второй шанс»");

        return new PetAssistResponse
        {
            RiskScore = risk,
            RiskLevel = level,
            RiskFactors = factors,
            GeneratedDescription = desc.Trim(),
            RecommendedTags = tags,
        };
    }

    public List<Dictionary<string, object>> ListCatalogWithRisk()
    {
        lock (_sync)
        {
            return _pets.Select(p =>
            {
                var st = _petStats[p.Id];
                var risk = _petRisks[p.Id];
                return new Dictionary<string, object>
                {
                    ["pet"] = p,
                    ["risk_score"] = risk,
                    ["is_vulnerable"] = IsVulnerable(p, risk),
                    ["risk_factors"] = RiskModel.ExplainRisk(p),
                    ["impressions"] = st.Impressions,
                    ["likes"] = st.Likes,
                    ["helps"] = st.Helps,
                };
            }).ToList();
        }
    }

    public List<ApplicationItem> ListApplications(string? userId = null, string? status = null)
    {
        lock (_sync)
        {
            var items = new List<ApplicationItem>();
            foreach (var id in _applicationOrder)
            {
                if (!_applications.TryGetValue(id, out var app)) continue;
                if (!string.IsNullOrWhiteSpace(userId) && app.UserId != userId) continue;
                if (!string.IsNullOrWhiteSpace(status) && status != "all" && app.Status != status) continue;
                items.Add(app);
            }
            return items;
        }
    }

    public string ApplicationUserId(string applicationId)
    {
        lock (_sync) return _applications[applicationId].UserId;
    }

    public ApplicationItem DecideApplication(string applicationId, string decision, string feedback)
    {
        lock (_sync)
        {
            if (!_applications.TryGetValue(applicationId, out var app))
                throw new KeyNotFoundException($"Заявка '{applicationId}' не найдена");

            var cleanFb = feedback.Trim();
            if (decision == "approve")
            {
                app.Status = "matched";
                app.OwnerFeedback = string.IsNullOrEmpty(cleanFb) ? "Анкета отлично подходит! Будем рады знакомству." : cleanFb;
                if (app.Messages.Count == 0)
                {
                    app.Messages.Add(new ChatMessage
                    {
                        Id = "msg_001",
                        Sender = "owner",
                        SenderName = $"{app.Pet.ShelterName} ({app.Pet.CuratorContact})",
                        Text = $"Здравствуйте! Мы посмотрели вашу анкету — вы отлично подходите для {app.Pet.Name}. {app.OwnerFeedback} Когда вам удобно пообщаться и познакомиться?",
                        Timestamp = DateTime.Now.ToString("HH:mm"),
                    });
                }
            }
            else
            {
                app.Status = "rejected";
                app.OwnerFeedback = string.IsNullOrEmpty(cleanFb) ? "Спасибо за отклик! Сейчас ищем немного другие условия для этого питомца." : cleanFb;
            }
            _db.SaveApplication(app);
            return app;
        }
    }

    public ChatMessage SendChatMessage(string applicationId, string sender, string text)
    {
        lock (_sync)
        {
            if (!_applications.TryGetValue(applicationId, out var app))
                throw new KeyNotFoundException($"Заявка '{applicationId}' не найдена");
            if (app.Status != "matched")
                throw new UnauthorizedAccessException("Чат доступен только после взаимного выбора (одобрения хозяина)");

            var senderName = sender == "adopter"
                ? "Вы (кандидат)"
                : $"{app.Pet.ShelterName} ({app.Pet.CuratorContact})";

            var msg = new ChatMessage
            {
                Id = $"msg_{app.Messages.Count + 1:D3}",
                Sender = sender,
                SenderName = senderName,
                Text = text.Trim(),
                Timestamp = DateTime.Now.ToString("HH:mm"),
            };
            app.Messages.Add(msg);
            _db.SaveApplication(app);
            return msg;
        }
    }

    public List<ApplicationItem> ListChats(string userId) => ListApplications(userId, "matched");

    public Dictionary<string, object> GetMatches(string userId)
    {
        lock (_sync)
        {
            var session = GetOrCreateSessionLocked(userId);
            var apps = ListApplications(userId, null);
            return new Dictionary<string, object>
            {
                ["user_id"] = userId,
                ["matches"] = apps.Where(a => a.Status == "matched").Select(a => a.Pet).ToList(),
                ["applications"] = apps,
                ["helped"] = session.HelpedIds.Select(id => _petsById.GetValueOrDefault(id)).Where(p => p is not null).ToList(),
            };
        }
    }

    public TastePortraitResponse BuildTastePortrait(string userId)
    {
        lock (_sync)
        {
            var session = GetOrCreateSessionLocked(userId);
            var user = session.Profile;
            var likedPets = session.LikedIds.Select(id => _petsById.GetValueOrDefault(id)).Where(p => p is not null).Cast<Pet>().ToList();
            var dislikedPets = session.DislikedIds.Select(id => _petsById.GetValueOrDefault(id)).Where(p => p is not null).Cast<Pet>().ToList();

            int catPct = user.PreferredSpecies == "cat" ? 85 : (user.PreferredSpecies == "dog" ? 15 : 50);
            if (likedPets.Count > 0)
                catPct = (int)Math.Round(likedPets.Count(p => p.Species == "cat") * 100.0 / likedPets.Count);
            int dogPct = 100 - catPct;

            double avgEnergy = likedPets.Count > 0 ? likedPets.Average(p => p.EnergyLevel) : user.ActivityLevel;
            int energyPct = (int)Math.Round((avgEnergy - 1.0) / 4.0 * 100.0);
            string energyLabel = avgEnergy <= 2.2 ? "Спокойный" : (avgEnergy >= 3.8 ? "Энергичный" : "Умеренный");
            string sizeLabel = likedPets.Count > 0
                ? (likedPets.GroupBy(p => p.Size).OrderByDescending(g => g.Count()).First().Key switch { "small" => "Небольшой", "large" => "Крупный", _ => "Средний" })
                : "Средний";

            var effOpen = EffectiveOpenness(session);
            var vulnShare = likedPets.Count > 0
                ? (int)Math.Round(likedPets.Count(p => IsVulnerable(p, _petRisks[p.Id])) * 100.0 / likedPets.Count)
                : (int)Math.Round(effOpen * 100);

            var bioVec = BuildTrigramVec(string.IsNullOrWhiteSpace(user.Bio) ? "дом друг" : user.Bio);
            var topMatches = _pets
                .Select(p =>
                {
                    var (rel, _) = ComputeRelevance(session, p, bioVec);
                    var risk = _petRisks[p.Id];
                    return new PortraitPetMatch
                    {
                        PetId = p.Id,
                        Name = p.Name,
                        Species = p.Species,
                        AgeMonths = p.AgeMonths,
                        ImageUrl = p.ImageUrl,
                        CompatibilityPct = (int)Math.Round(rel * 100),
                        RiskPct = (int)Math.Round(risk * 100),
                        WhyFit = p.ApartmentOk ? "Подходит по образу жизни и графику" : "Хорошее совпадение по темпераменту",
                    };
                })
                .OrderByDescending(m => m.CompatibilityPct)
                .Take(3)
                .ToList();

            var likesTraits = new List<string>();
            if (catPct >= 60) likesTraits.Add("Кошки");
            else if (dogPct >= 60) likesTraits.Add("Собаки");
            else likesTraits.Add("И кошки, и собаки");
            likesTraits.Add(energyLabel);
            if (effOpen >= 0.65) likesTraits.Add("Готовность помочь «Второму шансу»");

            var dislikesTraits = dislikedPets.Count == 0
                ? new List<string> { "Пока мало пропусков для вывода" }
                : new List<string> { "Слишком отличающийся темперамент" };

            return new TastePortraitResponse
            {
                UserId = userId,
                SwipesCount = session.SwipedIds.Count,
                LikesCount = session.LikedIds.Count,
                HelpsCount = session.HelpedIds.Count,
                DislikesCount = session.DislikedIds.Count,
                ConfidenceLabel = session.SwipedIds.Count >= 5 ? "Точный портрет по свайпам" : "По анкете и первым свайпам",
                ArchetypeTitle = effOpen >= 0.7 ? "Заботливый защитник «Второго шанса»" : "Внимательный компаньон",
                ArchetypeEmoji = catPct >= 60 ? "🐱" : (dogPct >= 60 ? "🐶" : "🐾"),
                Narrative = $"Вам ближе {energyLabel.ToLowerInvariant()} темперамент и размер «{sizeLabel.ToLowerInvariant()}». Система Fair-AI учитывает вашу открытость ({(int)Math.Round(effOpen * 100)}%) и подбирает совместимых питомцев из приюта.",
                CatAffinityPct = catPct,
                DogAffinityPct = dogPct,
                PreferredEnergyLabel = energyLabel,
                PreferredEnergyPct = Math.Clamp(energyPct, 5, 100),
                PreferredSizeLabel = sizeLabel,
                OpennessPct = (int)Math.Round(effOpen * 100),
                OpennessDeltaPct = (int)Math.Round(session.OpennessDelta * 100),
                VulnerableLikeSharePct = vulnShare,
                LikesTraits = likesTraits,
                DislikesTraits = dislikesTraits,
                TopMatches = topMatches,
            };
        }
    }
}
