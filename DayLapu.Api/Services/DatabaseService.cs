using System.Security.Cryptography;
using System.Text.Json;
using DayLapu.Api.Models;
using Microsoft.Data.Sqlite;

namespace DayLapu.Api.Services;

public sealed class DatabaseService
{
    private readonly string _connectionString;
    private readonly string _seedPetsPath;
    private readonly JsonSerializerOptions _jsonOptions;

    public DatabaseService(string dbPath, string seedPetsPath)
    {
        var dir = Path.GetDirectoryName(dbPath);
        if (!string.IsNullOrEmpty(dir))
            Directory.CreateDirectory(dir);

        _connectionString = $"Data Source={dbPath}";
        _seedPetsPath = seedPetsPath;
        _jsonOptions = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            PropertyNameCaseInsensitive = true,
        };

        InitSchema();
        SeedInitialData();
    }

    private SqliteConnection OpenConnection()
    {
        var conn = new SqliteConnection(_connectionString);
        conn.Open();
        return conn;
    }

    private void InitSchema()
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            CREATE TABLE IF NOT EXISTS pets (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                species TEXT NOT NULL,
                breed TEXT NOT NULL,
                age_months INTEGER NOT NULL,
                size TEXT NOT NULL,
                gender TEXT NOT NULL,
                color TEXT NOT NULL,
                is_dark_coat INTEGER NOT NULL DEFAULT 0,
                health_status TEXT NOT NULL DEFAULT 'healthy',
                special_needs_note TEXT NOT NULL DEFAULT '',
                vaccinated INTEGER NOT NULL DEFAULT 1,
                sterilized INTEGER NOT NULL DEFAULT 1,
                kids_ok INTEGER NOT NULL DEFAULT 1,
                other_pets_ok INTEGER NOT NULL DEFAULT 1,
                apartment_ok INTEGER NOT NULL DEFAULT 1,
                energy_level INTEGER NOT NULL DEFAULT 3,
                alone_hours_max INTEGER NOT NULL DEFAULT 8,
                experience_needed INTEGER NOT NULL DEFAULT 1,
                days_in_shelter INTEGER NOT NULL DEFAULT 14,
                photo_count INTEGER NOT NULL DEFAULT 3,
                city TEXT NOT NULL DEFAULT 'Минск',
                shelter_name TEXT NOT NULL DEFAULT 'Приют «Доброе сердце»',
                curator_contact TEXT NOT NULL DEFAULT '@daylapu_minsk',
                description TEXT NOT NULL,
                image_url TEXT,
                gallery_urls TEXT NOT NULL DEFAULT '[]',
                avatar_palette TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS telegram_links (
                telegram_id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL UNIQUE REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS user_profiles (
                user_id TEXT PRIMARY KEY,
                data_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS swipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                pet_id TEXT NOT NULL,
                action TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS applications (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                pet_id TEXT NOT NULL,
                status TEXT NOT NULL,
                data_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS donations (
                id TEXT PRIMARY KEY,
                pet_id TEXT,
                pet_name TEXT NOT NULL,
                donor_name TEXT NOT NULL,
                user_id TEXT,
                amount REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'BYN',
                category TEXT NOT NULL,
                comment TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id TEXT PRIMARY KEY,
                pet_id TEXT,
                pet_name TEXT NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'BYN',
                receipt_note TEXT NOT NULL DEFAULT '',
                created_by TEXT,
                spent_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS charity_categories (
                name TEXT PRIMARY KEY,
                target_amount REAL NOT NULL DEFAULT 0,
                created_by TEXT,
                created_at TEXT NOT NULL
            );
            """;
        cmd.ExecuteNonQuery();

        // Safe migrations for existing DBs
        TryAddColumn(conn, "pets", "gallery_urls", "TEXT NOT NULL DEFAULT '[]'");
        TryAddColumn(conn, "donations", "user_id", "TEXT");
        TryAddColumn(conn, "expenses", "created_by", "TEXT");
        TryAddColumn(conn, "charity_categories", "target_amount", "REAL NOT NULL DEFAULT 0");
    }

    private static void TryAddColumn(SqliteConnection conn, string table, string column, string definition)
    {
        try
        {
            using var mig = conn.CreateCommand();
            mig.CommandText = $"ALTER TABLE {table} ADD COLUMN {column} {definition}";
            mig.ExecuteNonQuery();
        }
        catch
        {
            // column already exists
        }
    }

    private void SeedInitialData()
    {
        using var conn = OpenConnection();

        if (ExecuteScalarLong(conn, "SELECT COUNT(*) FROM users") == 0)
        {
            var now = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss");
            var seedUsers = new (string Id, string Name, string Email, string Pass, string Role)[]
            {
                ("usr_shelter", "Приют «Доброе сердце»", "shelter@daylapu.by", "demo123", "shelter"),
                ("usr_admin", "Администратор платформы", "admin@daylapu.by", "demo123", "admin"),
                ("usr_user", "Анна (Усыновитель)", "user@daylapu.by", "demo123", "user"),
            };
            using var tx = conn.BeginTransaction();
            foreach (var u in seedUsers)
            {
                using var cmd = conn.CreateCommand();
                cmd.CommandText = """
                    INSERT INTO users (id, name, email, password_hash, role, created_at)
                    VALUES ($id, $name, $email, $hash, $role, $at)
                    """;
                cmd.Parameters.AddWithValue("$id", u.Id);
                cmd.Parameters.AddWithValue("$name", u.Name);
                cmd.Parameters.AddWithValue("$email", u.Email);
                cmd.Parameters.AddWithValue("$hash", HashPassword(u.Pass));
                cmd.Parameters.AddWithValue("$role", u.Role);
                cmd.Parameters.AddWithValue("$at", now);
                cmd.ExecuteNonQuery();
            }
            tx.Commit();
        }

        if (ExecuteScalarLong(conn, "SELECT COUNT(*) FROM pets") == 0 && File.Exists(_seedPetsPath))
        {
            var json = File.ReadAllText(_seedPetsPath);
            var pets = JsonSerializer.Deserialize<List<Pet>>(json, _jsonOptions) ?? [];
            var dogPhotos = pets.Where(p => p.Species == "dog" && !string.IsNullOrEmpty(p.ImageUrl)).Select(p => p.ImageUrl!).ToList();
            var catPhotos = pets.Where(p => p.Species == "cat" && !string.IsNullOrEmpty(p.ImageUrl)).Select(p => p.ImageUrl!).ToList();
            var now = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss");
            using var tx = conn.BeginTransaction();
            for (int idx = 0; idx < pets.Count; idx++)
            {
                var pet = pets[idx];
                if (pet.GalleryUrls.Count == 0 && !string.IsNullOrEmpty(pet.ImageUrl))
                {
                    pet.GalleryUrls.Add(pet.ImageUrl);
                    var pool = pet.Species == "dog" ? dogPhotos : catPhotos;
                    if (pool.Count >= 3)
                    {
                        var p2 = pool[(idx + 3) % pool.Count];
                        var p3 = pool[(idx + 7) % pool.Count];
                        if (p2 != pet.ImageUrl) pet.GalleryUrls.Add(p2);
                        if (p3 != pet.ImageUrl && p3 != p2) pet.GalleryUrls.Add(p3);
                    }
                }
                InsertPet(conn, pet, now);
            }
            tx.Commit();
        }

        if (ExecuteScalarLong(conn, "SELECT COUNT(*) FROM donations") == 0)
        {
            var seedDonations = new (string Id, string? PetId, string PetName, string Donor, double Amount, string Cat, string Comment, string At)[]
            {
                ("don_001", "pet_03", "Грейс", "Анна К.", 85.0, "Лечение", "На курс поддержки суставов для Грейс", "2026-12-16 14:20"),
                ("don_002", "pet_07", "Тайсон", "Дмитрий М.", 50.0, "Корм", "На гипоаллергенный корм", "2026-12-17 11:05"),
                ("don_003", null, "Общий фонд приюта", "Елена В.", 120.0, "Стерилизация", "На плановую стерилизацию и прививки", "2026-12-18 16:40"),
                ("don_004", "pet_12", "Луна", "Игорь С.", 65.0, "Передержка", "Спасибо за заботу о малышах и старичках!", "2026-12-19 10:15"),
                ("don_005", null, "Общий фонд приюта", "Команда Т-Банк Хакатон", 150.0, "Корм", "Запас сухого и влажного корма на зиму", "2026-12-19 18:30"),
            };
            using var tx = conn.BeginTransaction();
            foreach (var d in seedDonations)
            {
                using var cmd = conn.CreateCommand();
                cmd.CommandText = """
                    INSERT INTO donations (id, pet_id, pet_name, donor_name, amount, currency, category, comment, created_at)
                    VALUES ($id, $pet_id, $pet_name, $donor, $amount, 'BYN', $cat, $comment, $at)
                    """;
                cmd.Parameters.AddWithValue("$id", d.Id);
                cmd.Parameters.AddWithValue("$pet_id", (object?)d.PetId ?? DBNull.Value);
                cmd.Parameters.AddWithValue("$pet_name", d.PetName);
                cmd.Parameters.AddWithValue("$donor", d.Donor);
                cmd.Parameters.AddWithValue("$amount", d.Amount);
                cmd.Parameters.AddWithValue("$cat", d.Cat);
                cmd.Parameters.AddWithValue("$comment", d.Comment);
                cmd.Parameters.AddWithValue("$at", d.At);
                cmd.ExecuteNonQuery();
            }
            tx.Commit();
        }

        if (ExecuteScalarLong(conn, "SELECT COUNT(*) FROM charity_categories") == 0)
        {
            var now = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss");
            using var tx = conn.BeginTransaction();
            foreach (var name in new[] { "Корм", "Лечение", "Передержка", "Стерилизация" })
            {
                using var cmd = conn.CreateCommand();
                cmd.CommandText = """
                    INSERT OR IGNORE INTO charity_categories (name, target_amount, created_by, created_at)
                    VALUES ($name, 0, NULL, $at)
                    """;
                cmd.Parameters.AddWithValue("$name", name);
                cmd.Parameters.AddWithValue("$at", now);
                cmd.ExecuteNonQuery();
            }
            tx.Commit();
        }

        if (ExecuteScalarLong(conn, "SELECT COUNT(*) FROM expenses") == 0)
        {
            var seedExpenses = new (string Id, string? PetId, string PetName, string Cat, string Title, double Amount, string Receipt, string At)[]
            {
                ("exp_001", "pet_03", "Грейс", "Лечение", "Рентген, анализы и хондропротекторы (клиника «Доктор Вет»)", 78.0, "Чек №4412 от 17.12.2026", "2026-12-17 16:10"),
                ("exp_002", null, "Общий фонд приюта", "Корм", "Закупка 30 кг корма премиум-класса для собак и кошек", 142.0, "Накладная №109-Б", "2026-12-18 12:30"),
                ("exp_003", null, "Общий фонд приюта", "Стерилизация", "Вакцинация (6 доз) + 2 плановые стерилизации", 110.0, "Акт ветклиники №88", "2026-12-19 09:45"),
                ("exp_004", "pet_12", "Луна", "Передержка", "Оплата тёплого вольера и пелёнок за декабрь", 45.0, "Расписка передержки №14", "2026-12-19 17:00"),
            };
            using var tx = conn.BeginTransaction();
            foreach (var e in seedExpenses)
            {
                using var cmd = conn.CreateCommand();
                cmd.CommandText = """
                    INSERT INTO expenses (id, pet_id, pet_name, category, title, amount, currency, receipt_note, spent_at)
                    VALUES ($id, $pet_id, $pet_name, $cat, $title, $amount, 'BYN', $receipt, $at)
                    """;
                cmd.Parameters.AddWithValue("$id", e.Id);
                cmd.Parameters.AddWithValue("$pet_id", (object?)e.PetId ?? DBNull.Value);
                cmd.Parameters.AddWithValue("$pet_name", e.PetName);
                cmd.Parameters.AddWithValue("$cat", e.Cat);
                cmd.Parameters.AddWithValue("$title", e.Title);
                cmd.Parameters.AddWithValue("$amount", e.Amount);
                cmd.Parameters.AddWithValue("$receipt", e.Receipt);
                cmd.Parameters.AddWithValue("$at", e.At);
                cmd.ExecuteNonQuery();
            }
            tx.Commit();
        }
    }

    private static long ExecuteScalarLong(SqliteConnection conn, string sql)
    {
        using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        var val = cmd.ExecuteScalar();
        return val is null or DBNull ? 0L : Convert.ToInt64(val);
    }

    private static double ExecuteScalarDouble(SqliteConnection conn, string sql)
    {
        using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        var val = cmd.ExecuteScalar();
        return val is null or DBNull ? 0.0 : Convert.ToDouble(val);
    }

    private static void InsertPet(SqliteConnection conn, Pet pet, string createdAt)
    {
        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO pets (
                id, name, species, breed, age_months, size, gender, color, is_dark_coat,
                health_status, special_needs_note, vaccinated, sterilized, kids_ok,
                other_pets_ok, apartment_ok, energy_level, alone_hours_max,
                experience_needed, days_in_shelter, photo_count, city, shelter_name,
                curator_contact, description, image_url, gallery_urls, avatar_palette, created_at
            ) VALUES (
                $id, $name, $species, $breed, $age, $size, $gender, $color, $dark,
                $health, $note, $vacc, $ster, $kids,
                $other, $apt, $energy, $alone,
                $exp, $days, $photos, $city, $shelter,
                $contact, $desc, $img, $gallery, $palette, $created
            )
            """;
        cmd.Parameters.AddWithValue("$id", pet.Id);
        cmd.Parameters.AddWithValue("$name", pet.Name);
        cmd.Parameters.AddWithValue("$species", pet.Species);
        cmd.Parameters.AddWithValue("$breed", pet.Breed);
        cmd.Parameters.AddWithValue("$age", pet.AgeMonths);
        cmd.Parameters.AddWithValue("$size", pet.Size);
        cmd.Parameters.AddWithValue("$gender", pet.Gender);
        cmd.Parameters.AddWithValue("$color", pet.Color);
        cmd.Parameters.AddWithValue("$dark", pet.IsDarkCoat ? 1 : 0);
        cmd.Parameters.AddWithValue("$health", pet.HealthStatus);
        cmd.Parameters.AddWithValue("$note", pet.SpecialNeedsNote);
        cmd.Parameters.AddWithValue("$vacc", pet.Vaccinated ? 1 : 0);
        cmd.Parameters.AddWithValue("$ster", pet.Sterilized ? 1 : 0);
        cmd.Parameters.AddWithValue("$kids", pet.KidsOk ? 1 : 0);
        cmd.Parameters.AddWithValue("$other", pet.OtherPetsOk ? 1 : 0);
        cmd.Parameters.AddWithValue("$apt", pet.ApartmentOk ? 1 : 0);
        cmd.Parameters.AddWithValue("$energy", pet.EnergyLevel);
        cmd.Parameters.AddWithValue("$alone", pet.AloneHoursMax);
        cmd.Parameters.AddWithValue("$exp", pet.ExperienceNeeded);
        cmd.Parameters.AddWithValue("$days", pet.DaysInShelter);
        cmd.Parameters.AddWithValue("$photos", pet.PhotoCount);
        cmd.Parameters.AddWithValue("$city", pet.City);
        cmd.Parameters.AddWithValue("$shelter", pet.ShelterName);
        cmd.Parameters.AddWithValue("$contact", pet.CuratorContact);
        cmd.Parameters.AddWithValue("$desc", pet.Description);
        cmd.Parameters.AddWithValue("$img", (object?)pet.ImageUrl ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$gallery", JsonSerializer.Serialize(pet.GalleryUrls));
        cmd.Parameters.AddWithValue("$palette", JsonSerializer.Serialize(pet.AvatarPalette));
        cmd.Parameters.AddWithValue("$created", createdAt);
        cmd.ExecuteNonQuery();
    }

    public List<Pet> LoadPets()
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT * FROM pets ORDER BY rowid ASC";
        using var reader = cmd.ExecuteReader();
        var list = new List<Pet>();
        while (reader.Read())
        {
            var paletteJson = reader.GetString(reader.GetOrdinal("avatar_palette"));
            var palette = string.IsNullOrWhiteSpace(paletteJson)
                ? new Dictionary<string, string>()
                : JsonSerializer.Deserialize<Dictionary<string, string>>(paletteJson) ?? new();

            var imgOrd = reader.GetOrdinal("image_url");
            var galOrd = reader.GetOrdinal("gallery_urls");
            var galJson = reader.IsDBNull(galOrd) ? "[]" : reader.GetString(galOrd);
            var gallery = string.IsNullOrWhiteSpace(galJson)
                ? new List<string>()
                : JsonSerializer.Deserialize<List<string>>(galJson) ?? new();
            var imgUrl = reader.IsDBNull(imgOrd) ? null : reader.GetString(imgOrd);
            if (gallery.Count == 0 && !string.IsNullOrEmpty(imgUrl))
                gallery.Add(imgUrl);

            list.Add(new Pet
            {
                Id = reader.GetString(reader.GetOrdinal("id")),
                Name = reader.GetString(reader.GetOrdinal("name")),
                Species = reader.GetString(reader.GetOrdinal("species")),
                Breed = reader.GetString(reader.GetOrdinal("breed")),
                AgeMonths = reader.GetInt32(reader.GetOrdinal("age_months")),
                Size = reader.GetString(reader.GetOrdinal("size")),
                Gender = reader.GetString(reader.GetOrdinal("gender")),
                Color = reader.GetString(reader.GetOrdinal("color")),
                IsDarkCoat = reader.GetInt32(reader.GetOrdinal("is_dark_coat")) != 0,
                HealthStatus = reader.GetString(reader.GetOrdinal("health_status")),
                SpecialNeedsNote = reader.GetString(reader.GetOrdinal("special_needs_note")),
                Vaccinated = reader.GetInt32(reader.GetOrdinal("vaccinated")) != 0,
                Sterilized = reader.GetInt32(reader.GetOrdinal("sterilized")) != 0,
                KidsOk = reader.GetInt32(reader.GetOrdinal("kids_ok")) != 0,
                OtherPetsOk = reader.GetInt32(reader.GetOrdinal("other_pets_ok")) != 0,
                ApartmentOk = reader.GetInt32(reader.GetOrdinal("apartment_ok")) != 0,
                EnergyLevel = reader.GetInt32(reader.GetOrdinal("energy_level")),
                AloneHoursMax = reader.GetInt32(reader.GetOrdinal("alone_hours_max")),
                ExperienceNeeded = reader.GetInt32(reader.GetOrdinal("experience_needed")),
                DaysInShelter = reader.GetInt32(reader.GetOrdinal("days_in_shelter")),
                PhotoCount = reader.GetInt32(reader.GetOrdinal("photo_count")),
                City = reader.GetString(reader.GetOrdinal("city")),
                ShelterName = reader.GetString(reader.GetOrdinal("shelter_name")),
                CuratorContact = reader.GetString(reader.GetOrdinal("curator_contact")),
                Description = reader.GetString(reader.GetOrdinal("description")),
                ImageUrl = imgUrl,
                GalleryUrls = gallery,
                AvatarPalette = palette,
            });
        }
        return list;
    }

    public void SavePet(Pet pet)
    {
        using var conn = OpenConnection();
        InsertPet(conn, pet, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
    }

    public void UpdatePet(Pet pet)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            UPDATE pets SET
                name = $name,
                breed = $breed,
                age_months = $age,
                health_status = $health,
                special_needs_note = $note,
                city = $city,
                shelter_name = $shelter,
                description = $desc,
                gallery_urls = $gallery
            WHERE id = $id
            """;
        cmd.Parameters.AddWithValue("$id", pet.Id);
        cmd.Parameters.AddWithValue("$name", pet.Name);
        cmd.Parameters.AddWithValue("$breed", pet.Breed);
        cmd.Parameters.AddWithValue("$age", pet.AgeMonths);
        cmd.Parameters.AddWithValue("$health", pet.HealthStatus);
        cmd.Parameters.AddWithValue("$note", pet.SpecialNeedsNote);
        cmd.Parameters.AddWithValue("$city", pet.City);
        cmd.Parameters.AddWithValue("$shelter", pet.ShelterName);
        cmd.Parameters.AddWithValue("$desc", pet.Description);
        cmd.Parameters.AddWithValue("$gallery", JsonSerializer.Serialize(pet.GalleryUrls));
        cmd.ExecuteNonQuery();
    }

    public void DeletePet(string petId)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "DELETE FROM pets WHERE id = $id";
        cmd.Parameters.AddWithValue("$id", petId);
        cmd.ExecuteNonQuery();
    }

    public static string HashPassword(string password)
    {
        var salt = RandomNumberGenerator.GetBytes(16);
        var hash = Rfc2898DeriveBytes.Pbkdf2(password, salt, 10000, HashAlgorithmName.SHA256, 32);
        return $"{Convert.ToBase64String(salt)}:{Convert.ToBase64String(hash)}";
    }

    public static bool VerifyPassword(string password, string stored)
    {
        var parts = stored.Split(':');
        if (parts.Length != 2) return false;
        var salt = Convert.FromBase64String(parts[0]);
        var expected = Convert.FromBase64String(parts[1]);
        var actual = Rfc2898DeriveBytes.Pbkdf2(password, salt, 10000, HashAlgorithmName.SHA256, 32);
        return CryptographicOperations.FixedTimeEquals(actual, expected);
    }

    public AuthUserDto RegisterUser(string name, string email, string password, string role)
    {
        var cleanEmail = email.Trim().ToLowerInvariant();
        var safeRole = role is "shelter" or "admin" or "user" ? role : "user";
        var id = $"usr_{Guid.NewGuid():N}"[..16];
        var now = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss");

        using var conn = OpenConnection();
        using (var check = conn.CreateCommand())
        {
            check.CommandText = "SELECT COUNT(*) FROM users WHERE email = $email";
            check.Parameters.AddWithValue("$email", cleanEmail);
            if (Convert.ToInt64(check.ExecuteScalar()) > 0)
                throw new InvalidOperationException("Пользователь с таким email уже зарегистрирован.");
        }

        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO users (id, name, email, password_hash, role, created_at)
            VALUES ($id, $name, $email, $hash, $role, $at)
            """;
        cmd.Parameters.AddWithValue("$id", id);
        cmd.Parameters.AddWithValue("$name", name.Trim());
        cmd.Parameters.AddWithValue("$email", cleanEmail);
        cmd.Parameters.AddWithValue("$hash", HashPassword(password));
        cmd.Parameters.AddWithValue("$role", safeRole);
        cmd.Parameters.AddWithValue("$at", now);
        cmd.ExecuteNonQuery();

        return new AuthUserDto { Id = id, Name = name.Trim(), Email = cleanEmail, Role = safeRole };
    }

    public AuthUserDto? AuthenticateUser(string email, string password)
    {
        var cleanEmail = email.Trim().ToLowerInvariant();
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT id, name, email, password_hash, role FROM users WHERE email = $email";
        cmd.Parameters.AddWithValue("$email", cleanEmail);
        using var r = cmd.ExecuteReader();
        if (!r.Read()) return null;
        var hash = r.GetString(3);
        if (!VerifyPassword(password, hash)) return null;
        return new AuthUserDto
        {
            Id = r.GetString(0),
            Name = r.GetString(1),
            Email = r.GetString(2),
            Role = r.GetString(4),
        };
    }

    public string TelegramAccount(long telegramId, string role)
    {
        using var conn = OpenConnection();
        using var tx = conn.BeginTransaction();
        using var cmd = conn.CreateCommand();
        cmd.Transaction = tx;
        cmd.Parameters.AddWithValue("$tg", telegramId);
        if (role == "user")
        {
            cmd.CommandText = """
                SELECT u.id FROM telegram_links l JOIN users u ON u.id=l.user_id
                WHERE l.telegram_id=$tg AND u.role='user' AND u.id != 'usr_user'
                """;
            if (cmd.ExecuteScalar() is string previous)
            {
                tx.Commit();
                return previous;
            }
        }

        // Only demo roles are shared. Telegram accounts have no password login.
        var id = role == "user" ? $"usr_{Guid.NewGuid():N}" : $"usr_{role}";
        var name = role switch
        {
            "shelter" => "Приют «Доброе сердце»",
            "admin" => "Администратор платформы",
            _ => "Друг животных",
        };
        cmd.CommandText = """
            INSERT INTO users (id,name,email,password_hash,role,created_at)
            VALUES ($uid,$name,$email,'!',$role,datetime('now')) ON CONFLICT(id) DO NOTHING
            """;
        cmd.Parameters.AddWithValue("$uid", id);
        cmd.Parameters.AddWithValue("$name", name);
        cmd.Parameters.AddWithValue("$role", role);
        cmd.Parameters.AddWithValue("$email", $"{id}@telegram.invalid");
        cmd.ExecuteNonQuery();
        if (role == "user")
        {
            cmd.CommandText = """
                INSERT INTO telegram_links(telegram_id,user_id) VALUES ($tg,$uid)
                ON CONFLICT(telegram_id) DO UPDATE SET user_id=excluded.user_id
                """;
            cmd.ExecuteNonQuery();
        }
        tx.Commit();
        return id;
    }

    public AuthUserDto? GetUserById(string userId)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT id, name, email, role FROM users WHERE id = $id";
        cmd.Parameters.AddWithValue("$id", userId);
        using var r = cmd.ExecuteReader();
        if (!r.Read()) return null;
        return new AuthUserDto
        {
            Id = r.GetString(0),
            Name = r.GetString(1),
            Email = r.GetString(2),
            Role = r.GetString(3),
        };
    }

    public void SaveProfile(UserProfile profile)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO user_profiles (user_id, data_json, updated_at)
            VALUES ($uid, $json, $at)
            ON CONFLICT(user_id) DO UPDATE SET
                data_json = excluded.data_json,
                updated_at = excluded.updated_at
            """;
        cmd.Parameters.AddWithValue("$uid", profile.UserId);
        cmd.Parameters.AddWithValue("$json", JsonSerializer.Serialize(profile, _jsonOptions));
        cmd.Parameters.AddWithValue("$at", DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
        cmd.ExecuteNonQuery();
    }

    public Dictionary<string, UserProfile> LoadProfiles()
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT user_id, data_json FROM user_profiles";
        using var reader = cmd.ExecuteReader();
        var dict = new Dictionary<string, UserProfile>();
        while (reader.Read())
        {
            var uid = reader.GetString(0);
            var prof = JsonSerializer.Deserialize<UserProfile>(reader.GetString(1), _jsonOptions);
            if (prof is not null) dict[uid] = prof;
        }
        return dict;
    }

    public void SaveSwipe(string userId, string petId, string action)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "INSERT INTO swipes (user_id, pet_id, action, created_at) VALUES ($uid, $pid, $act, $at)";
        cmd.Parameters.AddWithValue("$uid", userId);
        cmd.Parameters.AddWithValue("$pid", petId);
        cmd.Parameters.AddWithValue("$act", action);
        cmd.Parameters.AddWithValue("$at", DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
        cmd.ExecuteNonQuery();
    }

    public List<(string PetId, string Action)> LoadSwipes(string userId)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT pet_id, action FROM swipes WHERE user_id = $uid ORDER BY id ASC";
        cmd.Parameters.AddWithValue("$uid", userId);
        using var reader = cmd.ExecuteReader();
        var list = new List<(string, string)>();
        while (reader.Read())
        {
            list.Add((reader.GetString(0), reader.GetString(1)));
        }
        return list;
    }

    public void ClearSwipes(string userId)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "DELETE FROM swipes WHERE user_id = $uid";
        cmd.Parameters.AddWithValue("$uid", userId);
        cmd.ExecuteNonQuery();
    }

    public void SaveApplication(ApplicationItem app)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO applications (id, user_id, pet_id, status, data_json, created_at)
            VALUES ($id, $uid, $pid, $status, $json, $at)
            ON CONFLICT(id) DO UPDATE SET
                status = excluded.status,
                data_json = excluded.data_json
            """;
        cmd.Parameters.AddWithValue("$id", app.Id);
        cmd.Parameters.AddWithValue("$uid", app.UserId);
        cmd.Parameters.AddWithValue("$pid", app.Pet.Id);
        cmd.Parameters.AddWithValue("$status", app.Status);
        cmd.Parameters.AddWithValue("$json", JsonSerializer.Serialize(app, _jsonOptions));
        cmd.Parameters.AddWithValue("$at", app.CreatedAt);
        cmd.ExecuteNonQuery();
    }

    public List<ApplicationItem> LoadApplications()
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT data_json FROM applications ORDER BY rowid ASC";
        using var reader = cmd.ExecuteReader();
        var list = new List<ApplicationItem>();
        while (reader.Read())
        {
            var item = JsonSerializer.Deserialize<ApplicationItem>(reader.GetString(0), _jsonOptions);
            if (item is not null) list.Add(item);
        }
        return list;
    }

    public DonationItem AddDonation(string? petId, string petName, string donorName, double amount, string category, string comment, string? userId = null)
    {
        var now = DateTime.Now.ToString("yyyy-MM-dd HH:mm");
        var rounded = Math.Round(amount, 2);
        using var conn = OpenConnection();
        var seq = ExecuteScalarLong(conn, "SELECT COUNT(*) FROM donations") + 1;
        var id = $"don_{seq:D4}_{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO donations (id, pet_id, pet_name, donor_name, user_id, amount, currency, category, comment, created_at)
            VALUES ($id, $pid, $pname, $donor, $uid, $amount, 'BYN', $cat, $comment, $at)
            """;
        cmd.Parameters.AddWithValue("$id", id);
        cmd.Parameters.AddWithValue("$pid", (object?)petId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$pname", petName);
        cmd.Parameters.AddWithValue("$donor", donorName);
        cmd.Parameters.AddWithValue("$uid", (object?)userId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$amount", rounded);
        cmd.Parameters.AddWithValue("$cat", category);
        cmd.Parameters.AddWithValue("$comment", comment);
        cmd.Parameters.AddWithValue("$at", now);
        cmd.ExecuteNonQuery();

        return new DonationItem
        {
            Id = id,
            PetId = petId,
            PetName = petName,
            DonorName = donorName,
            UserId = userId,
            Amount = rounded,
            Currency = "BYN",
            Category = category,
            Comment = comment,
            CreatedAt = now,
        };
    }

    public ExpenseItem AddExpense(string? petId, string petName, string category, string title, double amount, string receiptNote, string? createdBy = null)
    {
        var now = DateTime.Now.ToString("yyyy-MM-dd HH:mm");
        var rounded = Math.Round(amount, 2);
        using var conn = OpenConnection();
        var seq = ExecuteScalarLong(conn, "SELECT COUNT(*) FROM expenses") + 1;
        var id = $"exp_{seq:D4}_{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO expenses (id, pet_id, pet_name, category, title, amount, currency, receipt_note, created_by, spent_at)
            VALUES ($id, $pid, $pname, $cat, $title, $amount, 'BYN', $receipt, $cby, $at)
            """;
        cmd.Parameters.AddWithValue("$id", id);
        cmd.Parameters.AddWithValue("$pid", (object?)petId ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$pname", petName);
        cmd.Parameters.AddWithValue("$cat", category);
        cmd.Parameters.AddWithValue("$title", title);
        cmd.Parameters.AddWithValue("$amount", rounded);
        cmd.Parameters.AddWithValue("$receipt", receiptNote);
        cmd.Parameters.AddWithValue("$cby", (object?)createdBy ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$at", now);
        cmd.ExecuteNonQuery();

        return new ExpenseItem
        {
            Id = id,
            PetId = petId,
            PetName = petName,
            Category = category,
            Title = title,
            Amount = rounded,
            Currency = "BYN",
            ReceiptNote = receiptNote,
            CreatedBy = createdBy,
            SpentAt = now,
        };
    }

    public Dictionary<string, double> GetDonationsByPet()
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT pet_id, COALESCE(SUM(amount), 0) FROM donations WHERE pet_id IS NOT NULL GROUP BY pet_id";
        using var reader = cmd.ExecuteReader();
        var map = new Dictionary<string, double>();
        while (reader.Read())
        {
            map[reader.GetString(0)] = Math.Round(reader.GetDouble(1), 2);
        }
        return map;
    }

    public List<(string Name, double TargetAmount)> ListCategoryDetails()
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT name, COALESCE(target_amount, 0) FROM charity_categories ORDER BY rowid ASC";
        using var reader = cmd.ExecuteReader();
        var list = new List<(string, double)>();
        while (reader.Read())
            list.Add((reader.GetString(0), Math.Round(reader.GetDouble(1), 2)));
        if (list.Count == 0)
        {
            foreach (var name in new[] { "Корм", "Лечение", "Передержка", "Стерилизация" })
                list.Add((name, 0.0));
        }
        return list;
    }

    public List<string> ListCategories() =>
        ListCategoryDetails().Select(c => c.Name).ToList();

    public bool CategoryExists(string name)
    {
        var clean = (name ?? "").Trim();
        if (clean.Length == 0) return false;
        return ListCategories().Any(c => string.Equals(c, clean, StringComparison.OrdinalIgnoreCase));
    }

    public string AddCategory(string name, double targetAmount, string? createdBy)
    {
        var clean = (name ?? "").Trim();
        var existing = ListCategories()
            .FirstOrDefault(c => string.Equals(c, clean, StringComparison.OrdinalIgnoreCase));
        if (existing is not null)
            throw new InvalidOperationException($"Статья «{existing}» уже существует.");

        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO charity_categories (name, target_amount, created_by, created_at)
            VALUES ($name, $target, $by, $at)
            """;
        cmd.Parameters.AddWithValue("$name", clean);
        cmd.Parameters.AddWithValue("$target", Math.Round(targetAmount, 2));
        cmd.Parameters.AddWithValue("$by", (object?)createdBy ?? DBNull.Value);
        cmd.Parameters.AddWithValue("$at", DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"));
        cmd.ExecuteNonQuery();
        return clean;
    }

    public List<DonationItem> GetDonationsByUser(string userId)
    {
        using var conn = OpenConnection();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT * FROM donations WHERE user_id = $uid ORDER BY rowid DESC";
        cmd.Parameters.AddWithValue("$uid", userId);
        using var r = cmd.ExecuteReader();
        var list = new List<DonationItem>();
        while (r.Read())
        {
            list.Add(new DonationItem
            {
                Id = r.GetString(r.GetOrdinal("id")),
                PetId = r.IsDBNull(r.GetOrdinal("pet_id")) ? null : r.GetString(r.GetOrdinal("pet_id")),
                PetName = r.GetString(r.GetOrdinal("pet_name")),
                DonorName = r.GetString(r.GetOrdinal("donor_name")),
                UserId = r.IsDBNull(r.GetOrdinal("user_id")) ? null : r.GetString(r.GetOrdinal("user_id")),
                Amount = Math.Round(r.GetDouble(r.GetOrdinal("amount")), 2),
                Currency = r.GetString(r.GetOrdinal("currency")),
                Category = r.GetString(r.GetOrdinal("category")),
                Comment = r.GetString(r.GetOrdinal("comment")),
                CreatedAt = r.GetString(r.GetOrdinal("created_at")),
            });
        }
        return list;
    }

    public CharitySummary GetCharitySummary()
    {
        using var conn = OpenConnection();
        var totalDonated = Math.Round(ExecuteScalarDouble(conn, "SELECT COALESCE(SUM(amount), 0) FROM donations"), 2);
        var totalSpent = Math.Round(ExecuteScalarDouble(conn, "SELECT COALESCE(SUM(amount), 0) FROM expenses"), 2);
        var donCount = (int)ExecuteScalarLong(conn, "SELECT COUNT(*) FROM donations");
        var expCount = (int)ExecuteScalarLong(conn, "SELECT COUNT(*) FROM expenses");

        var donCats = new Dictionary<string, double>();
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = "SELECT category, COALESCE(SUM(amount), 0) FROM donations GROUP BY category";
            using var r = cmd.ExecuteReader();
            while (r.Read()) donCats[r.GetString(0)] = Math.Round(r.GetDouble(1), 2);
        }

        var expCats = new Dictionary<string, double>();
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = "SELECT category, COALESCE(SUM(amount), 0) FROM expenses GROUP BY category";
            using var r = cmd.ExecuteReader();
            while (r.Read()) expCats[r.GetString(0)] = Math.Round(r.GetDouble(1), 2);
        }

        var allCats = new SortedSet<string>(["Корм", "Лечение", "Передержка", "Стерилизация"]);
        var catTargets = new Dictionary<string, double>();
        using (var catCmd = conn.CreateCommand())
        {
            catCmd.CommandText = "SELECT name, COALESCE(target_amount, 0) FROM charity_categories";
            using var cr = catCmd.ExecuteReader();
            while (cr.Read())
            {
                var catName = cr.GetString(0);
                allCats.Add(catName);
                catTargets[catName] = Math.Round(cr.GetDouble(1), 2);
            }
        }
        foreach (var k in donCats.Keys) allCats.Add(k);
        foreach (var k in expCats.Keys) allCats.Add(k);

        var byCategory = allCats.Select(cat =>
        {
            var d = donCats.GetValueOrDefault(cat, 0.0);
            var s = expCats.GetValueOrDefault(cat, 0.0);
            return new CategorySummary
            {
                Category = cat,
                Donated = d,
                Spent = s,
                Balance = Math.Round(d - s, 2),
                TargetAmount = catTargets.GetValueOrDefault(cat, 0.0),
            };
        }).ToList();

        var recentDonations = new List<DonationItem>();
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = "SELECT * FROM donations ORDER BY rowid DESC LIMIT 30";
            using var r = cmd.ExecuteReader();
            while (r.Read())
            {
                recentDonations.Add(new DonationItem
                {
                    Id = r.GetString(r.GetOrdinal("id")),
                    PetId = r.IsDBNull(r.GetOrdinal("pet_id")) ? null : r.GetString(r.GetOrdinal("pet_id")),
                    PetName = r.GetString(r.GetOrdinal("pet_name")),
                    DonorName = r.GetString(r.GetOrdinal("donor_name")),
                    UserId = r.IsDBNull(r.GetOrdinal("user_id")) ? null : r.GetString(r.GetOrdinal("user_id")),
                    Amount = Math.Round(r.GetDouble(r.GetOrdinal("amount")), 2),
                    Currency = r.GetString(r.GetOrdinal("currency")),
                    Category = r.GetString(r.GetOrdinal("category")),
                    Comment = r.GetString(r.GetOrdinal("comment")),
                    CreatedAt = r.GetString(r.GetOrdinal("created_at")),
                });
            }
        }

        var recentExpenses = new List<ExpenseItem>();
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = "SELECT * FROM expenses ORDER BY rowid DESC LIMIT 30";
            using var r = cmd.ExecuteReader();
            while (r.Read())
            {
                recentExpenses.Add(new ExpenseItem
                {
                    Id = r.GetString(r.GetOrdinal("id")),
                    PetId = r.IsDBNull(r.GetOrdinal("pet_id")) ? null : r.GetString(r.GetOrdinal("pet_id")),
                    PetName = r.GetString(r.GetOrdinal("pet_name")),
                    Category = r.GetString(r.GetOrdinal("category")),
                    Title = r.GetString(r.GetOrdinal("title")),
                    Amount = Math.Round(r.GetDouble(r.GetOrdinal("amount")), 2),
                    Currency = r.GetString(r.GetOrdinal("currency")),
                    ReceiptNote = r.GetString(r.GetOrdinal("receipt_note")),
                    CreatedBy = r.IsDBNull(r.GetOrdinal("created_by")) ? null : r.GetString(r.GetOrdinal("created_by")),
                    SpentAt = r.GetString(r.GetOrdinal("spent_at")),
                });
            }
        }

        var donByDate = new Dictionary<string, double>();
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = "SELECT substr(created_at, 1, 10) AS dt, COALESCE(SUM(amount), 0) FROM donations GROUP BY dt ORDER BY dt ASC";
            using var r = cmd.ExecuteReader();
            while (r.Read()) donByDate[r.GetString(0)] = Math.Round(r.GetDouble(1), 2);
        }

        var expByDate = new Dictionary<string, double>();
        using (var cmd = conn.CreateCommand())
        {
            cmd.CommandText = "SELECT substr(spent_at, 1, 10) AS dt, COALESCE(SUM(amount), 0) FROM expenses GROUP BY dt ORDER BY dt ASC";
            using var r = cmd.ExecuteReader();
            while (r.Read()) expByDate[r.GetString(0)] = Math.Round(r.GetDouble(1), 2);
        }

        var allDates = new SortedSet<string>(donByDate.Keys.Concat(expByDate.Keys));
        var timeline = allDates.Select(dt => new TimelinePoint
        {
            Date = dt,
            Donated = donByDate.GetValueOrDefault(dt, 0.0),
            Spent = expByDate.GetValueOrDefault(dt, 0.0),
        }).ToList();

        return new CharitySummary
        {
            Currency = "BYN",
            TotalDonated = totalDonated,
            TotalSpent = totalSpent,
            Balance = Math.Round(totalDonated - totalSpent, 2),
            DonationsCount = donCount,
            ExpensesCount = expCount,
            ByCategory = byCategory,
            RecentDonations = recentDonations,
            RecentExpenses = recentExpenses,
            Timeline = timeline,
        };
    }
}
