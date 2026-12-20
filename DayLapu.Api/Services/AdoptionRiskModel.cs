using System.Text.Json;
using DayLapu.Api.Models;

namespace DayLapu.Api.Services;

public sealed class AdoptionRiskModel
{
    public string Source { get; } = "calibrated_dotnet_logit";
    public bool IsKaggleEnsemble { get; }
    public Dictionary<string, double> KaggleMetrics { get; } = new();

    public AdoptionRiskModel(string artifactsDir)
    {
        var schemaPath = Path.Combine(artifactsDir, "feature_schema.json");
        if (File.Exists(schemaPath))
        {
            try
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(schemaPath));
                if (doc.RootElement.TryGetProperty("metrics", out var metricsEl) && metricsEl.ValueKind == JsonValueKind.Object)
                {
                    foreach (var prop in metricsEl.EnumerateObject())
                    {
                        if (prop.Value.ValueKind == JsonValueKind.Number && prop.Value.TryGetDouble(out var v))
                            KaggleMetrics[prop.Name] = v;
                    }
                    if (KaggleMetrics.Count > 0)
                    {
                        IsKaggleEnsemble = true;
                        Source = "dotnet_calibrated_with_kaggle_audit";
                    }
                }
            }
            catch
            {
                // fallback to default calibrated model
            }
        }
    }

    public double PredictRisk(Pet pet)
    {
        var ageLog = Math.Log(1.0 + pet.AgeMonths);
        var sizeNum = pet.Size switch { "small" => 1.0, "large" => 3.0, _ => 2.0 };
        var healthNum = pet.HealthStatus switch { "minor_needs" => 2.0, "special_needs" => 3.0, _ => 1.0 };
        var isSenior = pet.AgeMonths >= 48 ? 1.0 : 0.0;
        var isBaby = pet.AgeMonths <= 5 ? 1.0 : 0.0;
        var isSpecial = pet.HealthStatus != "healthy" ? 1.0 : 0.0;
        var isDark = pet.IsDarkCoat ? 1.0 : 0.0;
        var isDog = pet.Species == "dog" ? 1.0 : 0.0;
        var daysLog = Math.Log(1.0 + pet.DaysInShelter);
        var sterilized = pet.Sterilized ? 1.0 : 0.0;

        var logit =
            -2.10
            + 0.46 * ageLog
            + 0.55 * isSenior
            - 0.75 * isBaby
            + 0.95 * (healthNum - 1.0)
            + 0.55 * isSpecial
            + 0.42 * isDark
            + 0.28 * (sizeNum == 3.0 ? 1.0 : 0.0)
            + 0.25 * isDog
            + 0.34 * Math.Max(0.0, daysLog - 3.6)
            - 0.16 * Math.Min(pet.PhotoCount, 5.0)
            - 0.18 * sterilized;

        var prob = 1.0 / (1.0 + Math.Exp(-logit));
        return Math.Round(Math.Clamp(prob, 0.02, 0.99), 4);
    }

    public List<string> ExplainRisk(Pet pet)
    {
        var factors = new List<string>();
        if (pet.HealthStatus == "special_needs")
            factors.Add("Особенность здоровья — многие боятся пробовать без объяснения");
        else if (pet.HealthStatus == "minor_needs")
            factors.Add("Требуется лёгкий бережный уход");

        if (pet.AgeMonths >= 60)
        {
            var years = Math.Round(pet.AgeMonths / 12.0, 1);
            factors.Add($"Взрослый возраст ({years:G} лет) — реже выбирают в обычных лентах");
        }
        else if (pet.AgeMonths >= 36)
        {
            factors.Add("Старше 3 лет — проигрывает щенкам и котятам по кликам");
        }

        if (pet.DaysInShelter >= 150)
            factors.Add($"Ищет дом уже {pet.DaysInShelter} дней");
        else if (pet.DaysInShelter >= 60)
            factors.Add($"Ждёт в приюте {pet.DaysInShelter} дней");

        if (pet.IsDarkCoat)
            factors.Add("Тёмный окрас (часто недооценён в лентах)");

        if (pet.PhotoCount <= 2)
            factors.Add("Мало фото в анкете — ниже органический CTR");

        if (pet.Size == "large" && pet.Species == "dog")
            factors.Add("Крупная собака — дольше ищет подходящее жильё");

        if (factors.Count == 0)
            factors.Add("Высокий естественный спрос (молодой и фотогеничный профиль)");

        return factors.Take(4).ToList();
    }
}
