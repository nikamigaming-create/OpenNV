using System.Text.Json;

namespace OpenNV.Runtime.Presentation.Speech;

/// <summary>Deterministic casting across sessions, maps and presentation modes. Only authored references can be selected.</summary>
internal sealed record VoiceCasting(string Id, float Pitch, int Seed)
{
    private sealed record Role(string Id, string Sex, string Register);
    private static readonly Lazy<Role[]> Cast = new(Load);
    private static Role[] Load()
    {
        using var stream = typeof(VoiceCasting).Assembly.GetManifestResourceStream("OpenNV.OriginalVoices")
            ?? throw new InvalidDataException("Original voice registry is absent.");
        using var data = JsonDocument.Parse(stream);
        return data.RootElement.GetProperty("references").EnumerateArray().Select(entry =>
            new Role(entry.GetProperty("id").GetString()!, entry.GetProperty("sex").GetString()!,
                entry.GetProperty("register").GetString()!)).ToArray();
    }

    private static uint Stable(string text)
    {
        var hash = 2166136261u;
        foreach (var c in text) hash = unchecked((hash ^ char.ToUpperInvariant(c)) * 16777619u);
        hash ^= hash >> 16;
        hash = unchecked(hash * 0x7feb352du);
        return hash ^ (hash >> 15);
    }

    internal static VoiceCasting For(string identity, bool? female, string? voiceType = null)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(identity);
        bool Has(string word) => voiceType?.Contains(word, StringComparison.OrdinalIgnoreCase) == true;
        var role = Has("robot") || Has("computer") || Has("eyebot") || Has("securitron") ? "system" :
            Has("ghoul") || Has("mutant") || Has("rough") ? "weathered" :
            Has("child") || Has("young") || Has("teen") ? "young" :
            Has("old") || Has("elder") || Has("senior") ? "senior" : "adult";
        var hash = Stable(identity);
        var sex = (female ?? ((hash >> 15) & 1) != 0) ? "f" : "m";
        var pool = Cast.Value.Where(r => r.Sex == sex && r.Register == role).ToArray();
        if (pool.Length == 0) throw new InvalidDataException("No authored voice matches this register.");
        var pitch = (Has("child") ? 1.10f : 1f) + ((int)((hash >> 8) % 111) - 55) / 1000f;
        return new(pool[hash % pool.Length].Id, pitch, (int)(hash & int.MaxValue));
    }

    /// <summary>A voice and its depth chosen by hand for one speaker.</summary>
    internal static VoiceCasting Named(string id, string identity, float pitch)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(identity);
        if (Cast.Value.All(role => role.Id != id)) throw new InvalidDataException($"There is no authored voice named {id}.");
        return new(id, pitch, (int)(Stable(identity) & int.MaxValue));
    }

    internal int SeedFor(string line) => Seed ^ (int)(Stable(line) & int.MaxValue);
}
