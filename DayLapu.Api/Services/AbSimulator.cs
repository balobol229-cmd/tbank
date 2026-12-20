using DayLapu.Api.Models;

namespace DayLapu.Api.Services;

public static class AbSimulator
{
    private static double Gini(int[] values)
    {
        if (values.Length == 0) return 0.0;
        var sum = values.Sum();
        if (sum == 0) return 0.0;
        var sorted = values.OrderBy(v => v).ToArray();
        var n = sorted.Length;
        double acc = 0.0;
        for (int i = 0; i < n; i++)
            acc += (2.0 * (i + 1) - n - 1) * sorted[i];
        return acc / (n * (double)sum);
    }

    private static double NextGaussian(Random rng, double mean = 0.0, double std = 1.0)
    {
        var u1 = 1.0 - rng.NextDouble();
        var u2 = 1.0 - rng.NextDouble();
        var randStdNormal = Math.Sqrt(-2.0 * Math.Log(u1)) * Math.Sin(2.0 * Math.PI * u2);
        return mean + std * randStdNormal;
    }

    public static SimulationResult Run(
        FairPetRecommender recommender,
        int nUsers = 300,
        int swipesPerUser = 7,
        double alpha = 0.35,
        double beta = 0.18,
        int seed = 42)
    {
        var pets = recommender.GetPetsSnapshot();
        var nPets = pets.Count;
        if (nPets == 0)
        {
            var empty = new PolicyMetrics { Mode = "empty" };
            return new SimulationResult
            {
                Baseline = empty,
                FairAi = empty,
                ParetoCurve = [],
                SummaryText = "Каталог пуст.",
            };
        }

        var risks = pets.Select(p => recommender.GetPetRisk(p.Id)).ToArray();
        var isVuln = pets.Select((p, i) => risks[i] >= 0.55 || p.AgeMonths >= 48 || p.HealthStatus != "healthy").ToArray();
        var visualBias = pets.Select(p =>
        {
            var isBabyCute = (p.AgeMonths <= 6 && p.HealthStatus == "healthy") ? 1.0 : 0.0;
            return 0.25 * isBabyCute
                + 0.03 * Math.Min(p.PhotoCount, 6)
                - (p.IsDarkCoat ? 0.08 : 0.0)
                - (p.HealthStatus == "special_needs" ? 0.14 : 0.0);
        }).ToArray();

        var rngUsers = new Random(seed);
        var uPrefCat = new bool[nUsers];
        var uActivity = new int[nUsers];
        var uHoursAway = new int[nUsers];
        var uOpenness = new double[nUsers];
        var uApt = new bool[nUsers];

        for (int u = 0; u < nUsers; u++)
        {
            uPrefCat[u] = rngUsers.NextDouble() < 0.48;
            uActivity[u] = rngUsers.Next(1, 6);
            uHoursAway[u] = rngUsers.Next(3, 11);
            // Approx Beta(2.2, 2.3) via averaged uniforms
            uOpenness[u] = Math.Clamp((rngUsers.NextDouble() + rngUsers.NextDouble() + rngUsers.NextDouble()) / 3.0, 0.05, 0.98);
            uApt[u] = rngUsers.NextDouble() < 0.85;
        }

        var trueRel = new double[nUsers, nPets];
        var likeProb = new double[nUsers, nPets];

        for (int u = 0; u < nUsers; u++)
        {
            for (int i = 0; i < nPets; i++)
            {
                var p = pets[i];
                var spMatch = (uPrefCat[u] ? (p.Species == "cat" ? 1.0 : 0.0) : (p.Species == "dog" ? 1.0 : 0.0));
                var enMatch = 1.0 - Math.Abs(uActivity[u] - p.EnergyLevel) / 4.0;
                var alMatch = uHoursAway[u] <= p.AloneHoursMax
                    ? 1.0
                    : Math.Max(0.2, 1.0 - (uHoursAway[u] - p.AloneHoursMax) * 0.22);
                var aptPen = (uApt[u] && !p.ApartmentOk) ? 0.35 : 1.0;

                var rel = Math.Clamp((0.40 * spMatch + 0.32 * enMatch + 0.28 * alMatch) * aptPen, 0.05, 0.98);
                trueRel[u, i] = rel;

                var vulnPen = isVuln[i] ? 0.22 * (1.0 - 0.92 * uOpenness[u]) : 0.0;
                likeProb[u, i] = Math.Clamp(0.54 * rel + 0.22 * visualBias[i] - vulnPen, 0.04, 0.92);
            }
        }

        var kSwipes = Math.Min(swipesPerUser, nPets);
        var vulnCount = Math.Max(isVuln.Count(v => v), 1);

        PolicyMetrics SimulatePolicy(string modeName, double aVal, double bVal)
        {
            var rng = new Random(seed + 101);
            var impressions = new int[nPets];
            var likes = new int[nPets];
            int totalLikes = 0;
            int totalSwipes = 0;
            int vulnImpressions = 0;
            int vulnLikes = 0;

            for (int u = 0; u < nUsers; u++)
            {
                var estRel = new double[nPets];
                for (int i = 0; i < nPets; i++)
                    estRel[i] = Math.Clamp(trueRel[u, i] + NextGaussian(rng, 0.0, 0.03), 0.0, 1.0);

                int[] chosen;
                if (modeName == "baseline")
                {
                    var scores = new double[nPets];
                    for (int i = 0; i < nPets; i++)
                    {
                        var ctr = likes[i] / (double)Math.Max(impressions[i], 1);
                        scores[i] = estRel[i] + 0.32 * visualBias[i] + 0.30 * ctr;
                    }
                    chosen = Enumerable.Range(0, nPets).OrderByDescending(i => scores[i]).Take(kSwipes).ToArray();
                }
                else
                {
                    var totImp = impressions.Sum() + 1.0;
                    var ucb = new double[nPets];
                    var scores = new double[nPets];
                    for (int i = 0; i < nPets; i++)
                    {
                        ucb[i] = Math.Min(1.0, Math.Sqrt(Math.Log(totImp + 2.0) / (impressions[i] + 1.0)));
                        scores[i] = estRel[i] + 0.55 * aVal * risks[i] * uOpenness[u] + (bVal + 0.15) * ucb[i];
                    }

                    var ranked = Enumerable.Range(0, nPets).OrderByDescending(i => scores[i]).ToArray();
                    var nQuota = Math.Min(vulnCount, Math.Max(1, (int)Math.Round(kSwipes * 0.28)));
                    var quotaPicks = Enumerable.Range(0, nPets)
                        .Where(i => isVuln[i])
                        .OrderByDescending(i => estRel[i] + 0.30 * ucb[i])
                        .Take(nQuota)
                        .ToArray();

                    var chosenList = new List<int>(kSwipes);
                    var used = new HashSet<int>();
                    int qi = 0, ri = 0;
                    for (int pos = 0; pos < kSwipes; pos++)
                    {
                        int? pick = null;
                        if ((pos % 4 == 1) && nQuota > 0)
                        {
                            while (qi < quotaPicks.Length)
                            {
                                var c = quotaPicks[qi++];
                                if (!used.Contains(c)) { pick = c; break; }
                            }
                        }
                        if (pick is null)
                        {
                            while (ri < ranked.Length)
                            {
                                var c = ranked[ri++];
                                if (!used.Contains(c)) { pick = c; break; }
                            }
                        }
                        if (pick.HasValue)
                        {
                            chosenList.Add(pick.Value);
                            used.Add(pick.Value);
                        }
                    }
                    chosen = chosenList.ToArray();
                }

                foreach (var petI in chosen)
                {
                    impressions[petI]++;
                    totalSwipes++;
                    if (isVuln[petI]) vulnImpressions++;
                    if (rng.NextDouble() < likeProb[u, petI])
                    {
                        likes[petI]++;
                        totalLikes++;
                        if (isVuln[petI]) vulnLikes++;
                    }
                }
            }

            return new PolicyMetrics
            {
                Mode = modeName,
                Alpha = Math.Round(aVal, 2),
                ExposureGini = Math.Round(Gini(impressions), 4),
                CatalogCoveragePct = Math.Round(impressions.Count(x => x >= 3) / (double)nPets * 100.0, 1),
                VulnerableImpressionSharePct = Math.Round(vulnImpressions / (double)Math.Max(totalSwipes, 1) * 100.0, 1),
                VulnerableMatches = vulnLikes,
                VulnerableMatchRatePerPet = Math.Round(vulnLikes / (double)vulnCount, 2),
                OverallLikeRatePct = Math.Round(totalLikes / (double)Math.Max(totalSwipes, 1) * 100.0, 1),
            };
        }

        var baseline = SimulatePolicy("baseline", 0.0, 0.0);
        var fairAi = SimulatePolicy("fair", alpha, beta);
        double[] paretoAlphas = [0.0, 0.15, 0.30, 0.45, 0.60];
        var paretoCurve = paretoAlphas.Select(a => SimulatePolicy("fair", a, beta)).ToList();

        var giniDrop = Math.Round((baseline.ExposureGini - fairAi.ExposureGini) / Math.Max(baseline.ExposureGini, 1e-6) * 100.0, 1);
        var vulnLift = Math.Round(fairAi.VulnerableMatches / (double)Math.Max(baseline.VulnerableMatches, 1), 2);
        var likeDiff = Math.Round(fairAi.OverallLikeRatePct - baseline.OverallLikeRatePct, 1);
        var sign = likeDiff >= 0 ? "+" : "";

        var summaryText =
            $"Fair-AI снизил неравенство показов (Gini) на {giniDrop}% " +
            $"(с {baseline.ExposureGini} до {fairAi.ExposureGini}), " +
            $"увеличил мэтчи для взрослых и особенных животных в {vulnLift}x " +
            $"({baseline.VulnerableMatches} → {fairAi.VulnerableMatches}) " +
            $"при изменении общего Like Rate на {sign}{likeDiff} п.п.";

        return new SimulationResult
        {
            Baseline = baseline,
            FairAi = fairAi,
            ParetoCurve = paretoCurve,
            SummaryText = summaryText,
        };
    }
}
