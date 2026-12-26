using OpenNV.Runtime.Presentation.Speech;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>The made voice of whoever has no recording. It belongs to the person, so they sound the same wherever they are met.</summary>
internal static class ClassicVoices
{
    /// <summary>The words for how deep somebody speaks, and how far each moves an authored voice.</summary>
    private static readonly Dictionary<string, float> Depths = new() { ["very deep"] = .86f, ["deep"] = .92f, ["low"] = .96f, ["middling"] = 1, ["high"] = 1.07f };

    internal static bool IsDepth(string word) => Depths.ContainsKey(word);

    internal static VoiceCasting For(string campaign, ClassicIdentity who)
    {
        var name = $"{campaign}/{who.Key}";
        if (who.Person?.Voice is { } described) return VoiceCasting.Named(described.Like, name, Depths[described.Depth]);
        var voice = VoiceCasting.For(name, who.Female, Role(who));
        return voice with { Pitch = voice.Pitch * Depth(who.Kind) };
    }

    private static string? Role(ClassicIdentity who) => who.Kind switch
    {
        ClassicKind.Robot => "robot",
        ClassicKind.Ghoul => "ghoul",
        ClassicKind.SuperMutant or ClassicKind.Deathclaw or ClassicKind.Boss => "mutant",
        ClassicKind.Child => "child",
        _ => who.Old ? "old" : who.Person?.Age == "young" ? "young" : null,
    };

    // The largest bodies speak from deeper down.
    private static float Depth(ClassicKind kind) => kind switch
    {
        ClassicKind.SuperMutant or ClassicKind.Boss => .88f,
        ClassicKind.Deathclaw => .82f,
        _ => 1,
    };
}
