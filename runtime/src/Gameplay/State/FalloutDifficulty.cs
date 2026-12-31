using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Gameplay.State;

internal enum FalloutDifficultyLevel { VeryEasy, Easy, Normal, Hard, VeryHard }

/// <summary>
/// How hard the later games were asked to be: how much of its harm a blow of the player's does, how much of it one the player takes,
/// and what a kill is worth. The numbers are the games' own; the choice may change at any moment.
/// </summary>
internal sealed class FalloutDifficulty(FalloutPluginStack records)
{
    private static readonly string[] Names = ["VE", "E", "N", "H", "VH"];

    internal static string Label(FalloutDifficultyLevel level) => level switch { FalloutDifficultyLevel.VeryEasy => "Very Easy", FalloutDifficultyLevel.VeryHard => "Very Hard", _ => level.ToString() };
    internal static FalloutDifficultyLevel After(FalloutDifficultyLevel level) => (FalloutDifficultyLevel)(((int)level + 1) % Names.Length);

    internal FalloutDifficultyLevel Level
    {
        get; set
        {
            if (!Enum.IsDefined(value)) throw new ArgumentOutOfRangeException(nameof(value));
            field = value;
        }
    } = FalloutDifficultyLevel.Normal;

    internal float ByPlayer => Setting("fDiffMultHPByPC");
    internal float ToPlayer => Setting("fDiffMultHPToPC");
    internal float Experience => Setting("fDiffMultXP");

    /// <summary>The share of a blow between these two that counts. Blows the player has no part in are never changed.</summary>
    internal float Share(bool fromPlayer, bool toPlayer) => fromPlayer == toPlayer ? 1 : fromPlayer ? ByPlayer : ToPlayer;

    /// <summary>What a kill is worth. Like every other reward it is rounded up.</summary>
    internal int ForKill(int reward) => (int)MathF.Ceiling(reward * Experience);

    private float Setting(string name)
    {
        var value = records.NumericSettings.Float(name + Names[(int)Level]);
        return float.IsFinite(value) && value >= 0 ? value : throw new InvalidDataException($"Difficulty setting {name}{Names[(int)Level]} is not a share.");
    }
}
