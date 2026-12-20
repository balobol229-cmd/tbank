using System.Collections.Concurrent;
using System.IO.Compression;
using System.Text.Json;
using DayLapu.Api.Models;
using DayLapu.Api.Services;
using Microsoft.AspNetCore.ResponseCompression;
using Microsoft.Extensions.FileProviders;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddResponseCompression(options =>
{
    options.EnableForHttps = true;
    options.Providers.Add<BrotliCompressionProvider>();
    options.Providers.Add<GzipCompressionProvider>();
    options.MimeTypes = ResponseCompressionDefaults.MimeTypes.Concat([
        "application/json",
        "application/javascript",
        "text/css",
        "text/html",
        "image/svg+xml",
    ]);
});
builder.Services.Configure<BrotliCompressionProviderOptions>(o => o.Level = CompressionLevel.Fastest);
builder.Services.Configure<GzipCompressionProviderOptions>(o => o.Level = CompressionLevel.Fastest);

builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower;
    options.SerializerOptions.PropertyNameCaseInsensitive = true;
});

var projectDir = builder.Environment.ContentRootPath;
var repoRoot = Directory.Exists(Path.Combine(projectDir, "app", "static"))
    ? projectDir
    : Path.GetFullPath(Path.Combine(projectDir, ".."));

var staticDir = Path.Combine(repoRoot, "app", "static");
var artifactsDir = Path.Combine(repoRoot, "artifacts");
var chartsDir = Path.Combine(artifactsDir, "charts");
var dbPath = Path.Combine(repoRoot, "data", "daylapu.db");
var seedPetsPath = Path.Combine(repoRoot, "data", "seed_pets.json");

var db = new DatabaseService(dbPath, seedPetsPath);
var riskModel = new AdoptionRiskModel(artifactsDir);
var recommender = new FairPetRecommender(db, riskModel);

builder.Services.AddSingleton(db);
builder.Services.AddSingleton(riskModel);
builder.Services.AddSingleton(recommender);

var app = builder.Build();
app.UseResponseCompression();

// Global clean error handler (no raw stack traces leaked)
app.Use(async (context, next) =>
{
    try
    {
        await next();
    }
    catch (BadHttpRequestException)
    {
        context.Response.StatusCode = 422;
        await context.Response.WriteAsJsonAsync(new
        {
            error = "validation_error",
            detail = "Некорректный формат запроса. Проверьте заполненные поля.",
        });
    }
    catch (KeyNotFoundException ex)
    {
        context.Response.StatusCode = 404;
        await context.Response.WriteAsJsonAsync(new
        {
            error = "http_error",
            detail = ex.Message,
        });
    }
    catch (UnauthorizedAccessException ex)
    {
        context.Response.StatusCode = 403;
        await context.Response.WriteAsJsonAsync(new
        {
            error = "http_error",
            detail = ex.Message,
        });
    }
    catch (InvalidOperationException ex)
    {
        context.Response.StatusCode = 409;
        await context.Response.WriteAsJsonAsync(new
        {
            error = "http_error",
            detail = ex.Message,
        });
    }
    catch (Exception)
    {
        context.Response.StatusCode = 500;
        await context.Response.WriteAsJsonAsync(new
        {
            error = "internal_error",
            detail = "Произошла внутренняя ошибка сервера. Попробуйте ещё раз.",
        });
    }
});

if (Directory.Exists(staticDir))
{
    app.UseStaticFiles(new StaticFileOptions
    {
        FileProvider = new PhysicalFileProvider(staticDir),
        RequestPath = "/static",
        OnPrepareResponse = ctx =>
        {
            ctx.Context.Response.Headers.CacheControl = "public, max-age=86400";
        },
    });
}

if (Directory.Exists(chartsDir))
{
    app.UseStaticFiles(new StaticFileOptions
    {
        FileProvider = new PhysicalFileProvider(chartsDir),
        RequestPath = "/artifacts-charts",
    });
}

var authTokens = new ConcurrentDictionary<string, string>();

string IssueToken(string userId)
{
    var token = $"dl_{Guid.NewGuid():N}";
    authTokens[token] = userId;
    return token;
}

string? SessionUser(HttpRequest request)
{
    var header = request.Headers.Authorization.ToString();
    return header.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase)
        && authTokens.TryGetValue(header[7..].Trim(), out var id) ? id : null;
}

void RequireOwner(HttpRequest request, string? id)
{
    if (id?.StartsWith("usr_", StringComparison.Ordinal) == true && SessionUser(request) != id)
        throw new UnauthorizedAccessException("Войди в свой аккаунт.");
}

// Single identity seam for reporting/dashboards: website token or Telegram Mini App
// token issued by /api/auth/telegram.
Viewer ResolveViewer(HttpRequest request)
{
    var userId = SessionUser(request);
    if (userId is not null)
    {
        var user = db.GetUserById(userId);
        if (user is not null)
            return new Viewer(user.Id, user.Role);
    }
    return new Viewer("", "guest");
}

bool IsOwnerRole(string role) => role is "shelter" or "admin";

CharitySummary BuildCharitySummary(Viewer viewer)
{
    var summary = db.GetCharitySummary();
    var allApps = recommender.ListApplications();
    var catalog = recommender.ListCatalogWithRisk();
    summary.PlatformTotals = new PlatformTotals
    {
        PetsCount = catalog.Count,
        VulnerableCount = catalog.Count(item => item["is_vulnerable"] is true),
        MatchedCount = allApps.Count(a => a.Status == "matched"),
        PendingCount = allApps.Count(a => a.Status == "pending"),
        TotalHelps = catalog.Sum(item => Convert.ToInt32(item["helps"])),
    };
    summary.Viewer = new CharityViewer { Id = viewer.Id, Role = viewer.Role };

    if (IsOwnerRole(viewer.Role))
    {
        summary.Scope = "owner";
        return summary;
    }

    // Public / adopter safe aggregate: no expenses, receipts or internal balance.
    summary.Scope = "public";
    summary.TotalSpent = 0;
    summary.ExpensesCount = 0;
    summary.Balance = 0;
    foreach (var category in summary.ByCategory)
    {
        category.Spent = 0;
        category.Balance = category.Donated;
    }
    foreach (var point in summary.Timeline)
        point.Spent = 0;
    summary.RecentExpenses = new List<ExpenseItem>();
    // Never expose other people's internal user ids to regular clients.
    foreach (var donation in summary.RecentDonations)
        donation.UserId = null;

    return summary;
}

IResult ValidationError(string detail) =>
    Results.Json(new { error = "validation_error", detail }, statusCode: 422);

app.MapPost("/api/auth/telegram", (TelegramLaunch launch) =>
{
    var secret = builder.Configuration["MINI_BOT_TOKEN"];
    if (string.IsNullOrWhiteSpace(secret))
        secret = builder.Configuration["TELEGRAM_BOT_TOKEN"];
    if (string.IsNullOrWhiteSpace(secret))
        return Results.Json(new { detail = "Вход через Telegram пока не настроен." }, statusCode: 503);
    if (launch.VerifiedId(secret) is not long tg)
        return Results.Json(new { detail = "Открой приложение заново из Telegram." }, statusCode: 401);
    if (launch.Role is not ("user" or "shelter" or "admin"))
        return ValidationError("Выбери роль.");
    var id = db.TelegramAccount(tg, launch.Role);
    var user = db.GetUserById(id);
    if (user == null) return Results.Unauthorized();
    return Results.Ok(new { status = "ok", token = IssueToken(id), user });
});

// Auth endpoints
app.MapPost("/api/auth/register", (RegisterRequest req) =>
{
    if (string.IsNullOrWhiteSpace(req.Name) || req.Name.Trim().Length < 2)
        return ValidationError("Введите имя (минимум 2 символа).");
    if (string.IsNullOrWhiteSpace(req.Email) || !req.Email.Contains('@'))
        return ValidationError("Введите корректный email.");
    if (string.IsNullOrWhiteSpace(req.Password) || req.Password.Length < 4)
        return ValidationError("Пароль должен содержать минимум 4 символа.");

    var user = db.RegisterUser(req.Name, req.Email, req.Password, req.Role);
    var token = IssueToken(user.Id);
    return Results.Ok(new { status = "ok", token, user });
});

app.MapPost("/api/auth/login", (LoginRequest req) =>
{
    if (string.IsNullOrWhiteSpace(req.Email) || string.IsNullOrWhiteSpace(req.Password))
        return ValidationError("Введите email и пароль.");

    var user = db.AuthenticateUser(req.Email, req.Password);
    if (user is null)
        return Results.Json(new { error = "http_error", detail = "Неверный email или пароль." }, statusCode: 401);

    var token = IssueToken(user.Id);
    return Results.Ok(new { status = "ok", token, user });
});

app.MapGet("/api/auth/me", (HttpRequest request) =>
{
    var authHeader = request.Headers.Authorization.ToString();
    var token = authHeader.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase)
        ? authHeader["Bearer ".Length..].Trim()
        : "";
    if (string.IsNullOrEmpty(token) || !authTokens.TryGetValue(token, out var userId))
        return Results.Json(new { error = "http_error", detail = "Требуется вход в аккаунт." }, statusCode: 401);

    var user = db.GetUserById(userId);
    if (user is null)
        return Results.Json(new { error = "http_error", detail = "Пользователь не найден." }, statusCode: 401);

    return Results.Ok(new { status = "ok", user });
});

// Frontend index
app.MapGet("/", () =>
{
    var indexPath = Path.Combine(staticDir, "index.html");
    return File.Exists(indexPath)
        ? Results.File(indexPath, "text/html; charset=utf-8")
        : Results.NotFound(new { error = "http_error", detail = "index.html не найден" });
});

app.MapGet("/api/health", () => Results.Ok(new
{
    status = "ok",
    backend = "ASP.NET Core (.NET)",
    db_connected = true,
    pets_count = recommender.PetsCount,
    risk_model_source = riskModel.Source,
    is_kaggle_ensemble = riskModel.IsKaggleEnsemble,
    kaggle_metrics = riskModel.KaggleMetrics,
}));

app.MapGet("/api/kaggle-report", () =>
{
    object? abSummary = null;
    var abPath = Path.Combine(artifactsDir, "ab_simulation_summary.json");
    if (File.Exists(abPath))
    {
        try { abSummary = JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(abPath)); }
        catch { abSummary = null; }
    }

    var chartDefs = new (string File, string Title)[]
    {
        ("bias_audit_petfinder.png", "Bias Audit на реальном PetFinder (кто застревает в приюте)"),
        ("roc_pr_curves.png", "ROC-AUC и Precision-Recall кривые ансамбля LightGBM + CatBoost"),
        ("feature_importance_risk.png", "Top-15 признаков риска долгого ожидания (LightGBM)"),
        ("ab_fairness_comparison.png", "A/B сравнение на PetFinder (500 анкет) и Pareto-кривая"),
    };

    var charts = chartDefs
        .Where(c => File.Exists(Path.Combine(chartsDir, c.File)))
        .Select(c => new { title = c.Title, url = $"/artifacts-charts/{c.File}" })
        .ToList();

    return Results.Ok(new
    {
        is_kaggle_ensemble = riskModel.IsKaggleEnsemble,
        model_source = riskModel.Source,
        metrics = riskModel.KaggleMetrics,
        ab_summary = abSummary,
        charts,
    });
});

app.MapGet("/api/profile/{userId}", (HttpRequest request, string userId) =>
{
    RequireOwner(request, userId);
    return Results.Ok(recommender.GetProfile(userId));
});

app.MapPut("/api/profile/{userId}", (HttpRequest request, string userId, UserProfile profile) =>
{
    RequireOwner(request, userId);
    if (profile.HoursAway < 0 || profile.HoursAway > 12 || profile.ActivityLevel < 1 || profile.ActivityLevel > 5)
        return ValidationError("Некорректные параметры профиля.");
    return Results.Ok(recommender.UpdateProfile(userId, profile));
});

app.MapGet("/api/recommendations", (HttpRequest request,
    string user_id = "demo_user",
    string mode = "fair",
    double alpha = 0.35,
    double beta = 0.14,
    int limit = 10) =>
{
    RequireOwner(request, user_id);
    var safeMode = mode == "baseline" ? "baseline" : "fair";
    var safeAlpha = Math.Clamp(alpha, 0.0, 1.0);
    var safeBeta = Math.Clamp(beta, 0.0, 0.5);
    var safeLimit = Math.Clamp(limit, 1, 30);
    return Results.Ok(recommender.Recommend(user_id, safeMode, safeAlpha, safeBeta, safeLimit));
});

app.MapPost("/api/swipe", (HttpRequest request, SwipeRequest payload) =>
{
    RequireOwner(request, payload.UserId);
    if (string.IsNullOrWhiteSpace(payload.PetId))
        return ValidationError("Не указан идентификатор питомца.");
    if (payload.Action is not ("like" or "dislike" or "help"))
        return ValidationError("Некорректное действие свайпа.");
    return Results.Ok(recommender.RecordSwipe(payload.UserId, payload.PetId, payload.Action));
});

app.MapPost("/api/session/reset", (HttpRequest request, string user_id = "demo_user") =>
{
    RequireOwner(request, user_id);
    var profile = recommender.ResetSession(user_id);
    return Results.Ok(new { status = "reset", user_id, profile });
});

app.MapGet("/api/pets", () => Results.Ok(new { items = recommender.ListCatalogWithRisk() }));

app.MapGet("/api/pets/{petId}", (string petId) =>
{
    var pet = recommender.GetPetById(petId);
    if (pet is null)
        return Results.Json(new { error = "http_error", detail = "Питомец не найден" }, statusCode: 404);

    var raisedMap = db.GetDonationsByPet();
    var raised = raisedMap.GetValueOrDefault(pet.Id, 0.0);
    var goal = pet.HealthStatus == "special_needs" ? 250.0 : (pet.HealthStatus == "minor_needs" ? 150.0 : 100.0);
    var risk = recommender.GetPetRisk(pet.Id);
    return Results.Ok(new
    {
        pet,
        risk_score = risk,
        is_vulnerable = risk >= 0.55 || pet.AgeMonths >= 48 || pet.HealthStatus != "healthy",
        risk_factors = riskModel.ExplainRisk(pet),
        donations_raised = raised,
        donation_goal = goal,
    });
});

app.MapPut("/api/pets/{petId}", (string petId, PetUpdateRequest payload) =>
{
    var updated = recommender.UpdatePet(petId, payload);
    return Results.Ok(new { status = "ok", pet = updated });
});

app.MapDelete("/api/pets/{petId}", (string petId) =>
{
    recommender.DeletePet(petId);
    return Results.Ok(new { status = "deleted", pet_id = petId });
});

app.MapPost("/api/pets", (NewPetCreate payload) =>
{
    if (string.IsNullOrWhiteSpace(payload.Name) || payload.Name.Trim().Length > 60)
        return ValidationError("Укажите корректную кличку (1–60 символов).");
    if (payload.Species is not ("cat" or "dog"))
        return ValidationError("Вид должен быть cat или dog.");
    if (payload.AgeMonths < 1 || payload.AgeMonths > 240)
        return ValidationError("Возраст должен быть от 1 до 240 месяцев.");
    if (string.IsNullOrWhiteSpace(payload.Description) || payload.Description.Trim().Length < 10)
        return ValidationError("Описание должно содержать минимум 10 символов.");
    return Results.Ok(recommender.AddPet(payload));
});

app.MapPost("/api/pets/assist", (PetAssistRequest payload) => Results.Ok(recommender.AssistNewPet(payload)));

app.MapGet("/api/catalog", (
    string species = "all",
    string health_status = "all",
    string age_group = "all",
    string city = "all",
    string q = "",
    string sort = "risk_desc") =>
{
    var items = recommender.ListCatalogWithRisk();
    var raisedMap = db.GetDonationsByPet();
    var query = (q ?? "").Trim().ToLowerInvariant();
    var filtered = new List<Dictionary<string, object>>();

    foreach (var row in items)
    {
        var pet = (Pet)row["pet"];
        if (species != "all" && pet.Species != species) continue;
        if (health_status != "all" && pet.HealthStatus != health_status) continue;
        if (city != "all" && !string.Equals(pet.City, city, StringComparison.OrdinalIgnoreCase)) continue;
        if (age_group == "young" && pet.AgeMonths > 12) continue;
        if (age_group == "adult" && !(pet.AgeMonths > 12 && pet.AgeMonths < 60)) continue;
        if (age_group == "senior" && pet.AgeMonths < 60) continue;
        if (!string.IsNullOrEmpty(query))
        {
            var hay = $"{pet.Name} {pet.Breed} {pet.Color} {pet.City} {pet.Description}".ToLowerInvariant();
            if (!hay.Contains(query)) continue;
        }

        var raised = raisedMap.GetValueOrDefault(pet.Id, 0.0);
        var goal = pet.HealthStatus == "special_needs" ? 250.0 : (pet.HealthStatus == "minor_needs" ? 150.0 : 100.0);
        var copy = new Dictionary<string, object>(row)
        {
            ["donations_raised"] = raised,
            ["donation_goal"] = goal,
        };
        filtered.Add(copy);
    }

    filtered = sort switch
    {
        "days_desc" => filtered.OrderByDescending(r => ((Pet)r["pet"]).DaysInShelter).ToList(),
        "age_asc" => filtered.OrderBy(r => ((Pet)r["pet"]).AgeMonths).ToList(),
        "raised_asc" => filtered.OrderBy(r => Convert.ToDouble(r["donations_raised"])).ToList(),
        _ => filtered.OrderByDescending(r => Convert.ToDouble(r["risk_score"])).ToList(),
    };

    return Results.Ok(new { total = filtered.Count, items = filtered });
});

app.MapPost("/api/donations", (HttpRequest request, DonationCreate payload) =>
{
    if (payload.Amount <= 0 || payload.Amount > 100000)
        return ValidationError("Сумма пожертвования должна быть от 0.01 до 100 000 BYN.");
    if (!db.CategoryExists(payload.Category))
        return ValidationError("Некорректная категория пожертвования.");

    var viewer = ResolveViewer(request);
    var petName = "Общий фонд приюта";
    string? petId = string.IsNullOrWhiteSpace(payload.PetId) ? null : payload.PetId.Trim();
    if (petId is not null)
    {
        var pet = recommender.GetPetById(petId);
        if (pet is null)
            return Results.Json(new { error = "http_error", detail = "Питомец не найден" }, statusCode: 404);
        petName = pet.Name;
        recommender.IncrementPetHelps(pet.Id);
    }

    var donor = string.IsNullOrWhiteSpace(payload.DonorName) ? "Анонимный друг" : payload.DonorName.Trim();
    var comment = (payload.Comment ?? "").Trim();
    var userId = viewer.Role == "guest" ? null : viewer.Id;
    var donation = db.AddDonation(petId, petName, donor, payload.Amount, payload.Category, comment, userId);

    return Results.Ok(new
    {
        status = "ok",
        donation,
        charity_summary = BuildCharitySummary(viewer),
    });
});

app.MapPost("/api/charity/expenses", (HttpRequest request, ExpenseCreate payload) =>
{
    var viewer = ResolveViewer(request);
    if (!IsOwnerRole(viewer.Role))
        return Results.Json(
            new { error = "http_error", detail = "Добавлять расходы может только приют или администратор." },
            statusCode: 403);

    if (payload.Amount <= 0 || payload.Amount > 100000)
        return ValidationError("Сумма расхода должна быть больше 0.");
    if (string.IsNullOrWhiteSpace(payload.Title) || payload.Title.Trim().Length < 3)
        return ValidationError("Укажите описание расхода (минимум 3 символа).");
    if (!db.CategoryExists(payload.Category))
        return ValidationError("Некорректная категория расхода.");

    var petName = "Общий фонд приюта";
    string? petId = string.IsNullOrWhiteSpace(payload.PetId) ? null : payload.PetId.Trim();
    if (petId is not null)
    {
        var pet = recommender.GetPetById(petId);
        if (pet is null)
            return Results.Json(new { error = "http_error", detail = "Питомец не найден" }, statusCode: 404);
        petName = pet.Name;
    }

    var receipt = string.IsNullOrWhiteSpace(payload.ReceiptNote) ? "Подтверждено куратором" : payload.ReceiptNote.Trim();
    var expense = db.AddExpense(petId, petName, payload.Category, payload.Title.Trim(), payload.Amount, receipt, viewer.Id);

    return Results.Ok(new
    {
        status = "ok",
        expense,
        charity_summary = BuildCharitySummary(viewer),
    });
});

app.MapGet("/api/charity/summary", (HttpRequest request) =>
{
    var viewer = ResolveViewer(request);
    return Results.Ok(BuildCharitySummary(viewer));
});

app.MapGet("/api/charity/categories", () =>
{
    var details = db.ListCategoryDetails();
    return Results.Ok(new
    {
        items = details.Select(c => c.Name).ToList(),
        targets = details.ToDictionary(c => c.Name, c => c.TargetAmount),
    });
});

app.MapPost("/api/charity/categories", (HttpRequest request, CategoryCreate payload) =>
{
    var viewer = ResolveViewer(request);
    if (!IsOwnerRole(viewer.Role))
        return Results.Json(
            new { error = "http_error", detail = "Добавлять статьи может только приют или администратор." },
            statusCode: 403);

    var name = (payload.Name ?? "").Trim();
    if (name.Length < 2 || name.Length > 40)
        return ValidationError("Название статьи должно быть от 2 до 40 символов.");
    if (double.IsNaN(payload.TargetAmount) || double.IsInfinity(payload.TargetAmount) ||
        payload.TargetAmount <= 0 || payload.TargetAmount > 10_000_000)
        return ValidationError("Укажите цель сбора — сумму больше 0 BYN.");

    try
    {
        var category = db.AddCategory(name, payload.TargetAmount, viewer.Id);
        var details = db.ListCategoryDetails();
        return Results.Ok(new
        {
            status = "ok",
            category,
            target_amount = Math.Round(payload.TargetAmount, 2),
            items = details.Select(c => c.Name).ToList(),
            targets = details.ToDictionary(c => c.Name, c => c.TargetAmount),
        });
    }
    catch (InvalidOperationException ex)
    {
        return Results.Json(new { error = "http_error", detail = ex.Message }, statusCode: 409);
    }
});

app.MapGet("/api/charity/me", (HttpRequest request) =>
{
    var viewer = ResolveViewer(request);
    if (viewer.Role == "guest")
        return Results.Json(new { error = "http_error", detail = "Требуется вход в аккаунт." }, statusCode: 401);

    var donations = db.GetDonationsByUser(viewer.Id);
    var helpedPetIds = donations
        .Where(d => !string.IsNullOrWhiteSpace(d.PetId))
        .Select(d => d.PetId!)
        .Distinct()
        .ToList();
    var helpedPets = helpedPetIds
        .Select(id => recommender.GetPetById(id))
        .Where(pet => pet is not null)
        .Select(pet => new
        {
            id = pet!.Id,
            name = pet.Name,
            species = pet.Species,
            image_url = pet.ImageUrl,
        })
        .ToList();
    var applications = recommender.ListApplications(viewer.Id, null);

    return Results.Ok(new
    {
        viewer = new { id = viewer.Id, role = viewer.Role },
        total_donated = Math.Round(donations.Sum(d => d.Amount), 2),
        donations_count = donations.Count,
        donations,
        helped_pets = helpedPets,
        applications,
        pending_count = applications.Count(a => a.Status == "pending"),
        matched_count = applications.Count(a => a.Status == "matched"),
    });
});

app.MapPost("/api/simulate", (SimulationRequest payload) =>
{
    var nUsers = Math.Clamp(payload.NUsers, 50, 1000);
    var swipes = Math.Clamp(payload.SwipesPerUser, 5, 30);
    var alpha = Math.Clamp(payload.Alpha, 0.0, 1.0);
    var beta = Math.Clamp(payload.Beta, 0.0, 0.5);
    return Results.Ok(AbSimulator.Run(recommender, nUsers, swipes, alpha, beta));
});

app.MapGet("/api/matches/{userId}", (HttpRequest request, string userId) =>
{
    RequireOwner(request, userId);
    return Results.Ok(recommender.GetMatches(userId));
});

app.MapGet("/api/applications", (HttpRequest request, string? user_id = null, string? status = null) =>
{
    if (string.IsNullOrWhiteSpace(user_id)) user_id = SessionUser(request) ?? "demo_user";
    RequireOwner(request, user_id);
    var allApps = recommender.ListApplications(user_id, null);
    var filtered = recommender.ListApplications(user_id, status);
    return Results.Ok(new
    {
        items = filtered,
        pending_count = allApps.Count(a => a.Status == "pending"),
        matched_count = allApps.Count(a => a.Status == "matched"),
    });
});

app.MapPost("/api/applications/{applicationId}/decision", (HttpRequest request, string applicationId, OwnerDecisionRequest payload) =>
{
    RequireOwner(request, recommender.ApplicationUserId(applicationId));
    if (payload.Decision is not ("approve" or "reject"))
        return ValidationError("Решение должно быть approve или reject.");
    return Results.Ok(recommender.DecideApplication(applicationId, payload.Decision, payload.Feedback ?? ""));
});

app.MapGet("/api/chats/{userId}", (HttpRequest request, string userId) =>
{
    RequireOwner(request, userId);
    return Results.Ok(new { items = recommender.ListChats(userId) });
});

app.MapPost("/api/chats/{applicationId}/messages", (HttpRequest request, string applicationId, SendMessageRequest payload) =>
{
    RequireOwner(request, recommender.ApplicationUserId(applicationId));
    if (string.IsNullOrWhiteSpace(payload.Text) || payload.Text.Trim().Length > 1000)
        return ValidationError("Текст сообщения должен быть от 1 до 1000 символов.");
    return Results.Ok(recommender.SendChatMessage(applicationId, payload.Sender, payload.Text));
});

app.MapGet("/api/taste-portrait/{userId}", (HttpRequest request, string userId) =>
{
    RequireOwner(request, userId);
    return Results.Ok(recommender.BuildTastePortrait(userId));
});

app.Run();

// Resolved identity of the current request. Kept as a single seam so a Telegram
// source can be added later without touching role gates or dashboard scoping.
public sealed record Viewer(string Id, string Role);
