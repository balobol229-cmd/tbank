using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.WebUtilities;

namespace DayLapu.Api.Services;

public record TelegramLaunch(string InitData, string Role)
{
    public long? VerifiedId(string? token)
    {
        if (string.IsNullOrWhiteSpace(token) || string.IsNullOrEmpty(InitData) || InitData.Length > 16384)
            return null;
        var fields = QueryHelpers.ParseQuery(InitData);
        if (fields.Values.Any(v => v.Count != 1) ||
            !fields.Remove("hash", out var hash) ||
            !fields.TryGetValue("user", out var user) ||
            !fields.TryGetValue("auth_date", out var timestamp) ||
            !long.TryParse(timestamp.ToString(), out var date))
            return null;
        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        if (date < now - 900 || date > now + 60) return null;
        var data = string.Join("\n", fields.OrderBy(p => p.Key, StringComparer.Ordinal)
            .Select(p => $"{p.Key}={p.Value}"));
        var key = HMACSHA256.HashData("WebAppData"u8, Encoding.UTF8.GetBytes(token));
        var digest = HMACSHA256.HashData(key, Encoding.UTF8.GetBytes(data));
        try
        {
            if (!CryptographicOperations.FixedTimeEquals(digest, Convert.FromHexString(hash.ToString())))
                return null;
            using var doc = JsonDocument.Parse(user.ToString());
            if (doc.RootElement.ValueKind == JsonValueKind.Object &&
                doc.RootElement.TryGetProperty("id", out var id) && id.ValueKind == JsonValueKind.Number &&
                id.TryGetInt64(out var value) && value > 0) return value;
        }
        catch (FormatException) { return null; }
        catch (JsonException) { return null; }
        return null;
    }
}
