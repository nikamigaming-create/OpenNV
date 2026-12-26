using System.Text.Json;

namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A whole game of Tactics.</summary>
/// <param name="Before">The journey as it was when the squad went into the mission, for whoever wants to begin the mission again.</param>
/// <param name="Journey">The journey as it is now.</param>
/// <param name="Mission">Null while they are on the world map.</param>
internal sealed record TacticsGameSave(int Version, TacticsSavedJourney Before, TacticsSavedJourney Journey, TacticsSave? Mission)
{
    internal const int CurrentVersion = 4;

    internal void Write(string file)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(file))!);
        // Half a file would be worth nothing, so the old one stays until the new one is whole.
        var beside = file + ".new";
        File.WriteAllBytes(beside, JsonSerializer.SerializeToUtf8Bytes(this, TacticsSave.Options));
        File.Move(beside, file, overwrite: true);
    }

    internal static TacticsGameSave Read(string file, Content.TacticsContent? content = null)
    {
        using var document = JsonDocument.Parse(File.ReadAllBytes(file));
        if (!document.RootElement.TryGetProperty(nameof(Version), out var field) || !field.TryGetInt32(out var version))
            throw new InvalidDataException("The save has no version.");
        if (version == 3 && content is not null) return TacticsEarlierSave.Read(document.RootElement, content);
        if (version != CurrentVersion) throw new InvalidDataException($"Unsupported Tactics save version {version}.");
        return document.Deserialize<TacticsGameSave>(TacticsSave.Options) ?? throw new InvalidDataException("The save is empty.");
    }

    /// <summary>Whether two squads are the same people with the same things.</summary>
    internal static bool AreSame(IReadOnlyList<TacticsTraveller> one, IReadOnlyList<TacticsTraveller> other) => Written(one).AsSpan().SequenceEqual(Written(other));

    private static byte[] Written(IReadOnlyList<TacticsTraveller> squad) => JsonSerializer.SerializeToUtf8Bytes(squad, TacticsSave.Options);
}
