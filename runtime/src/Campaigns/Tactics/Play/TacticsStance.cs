namespace OpenNV.Runtime.Campaigns.Tactics.Play;

internal enum TacticsStance { Stand, Crouch, Prone }

/// <summary>How tall somebody is in a stance and how fast they get along in it.</summary>
/// <param name="Height">In the game's units.</param>
/// <param name="EyeHeight">From where they look and shoot, in the game's units.</param>
/// <param name="MetresPerSecond">The game's sprites say how far each picture of a walk moves on, and show ten of them in a second.</param>
internal readonly record struct TacticsBearing(int Height, float EyeHeight, float MetresPerSecond)
{
    internal const float RunMetresPerSecond = 5;

    // A person lying flat in a bunk does not prop themselves up to crawl or shoot.
    internal static TacticsBearing Rest { get; } = new(2, .9f, 0);

    private static readonly TacticsBearing[] All = [new(8, 6.5f, 1.4f), new(5, 4, .9f), new(3, 1.5f, .75f)];

    internal static TacticsBearing Of(TacticsStance stance) => All[(int)stance];

    /// <summary>The mission can give an actor its own standing height, in the same units as scenery.</summary>
    internal static TacticsBearing Of(TacticsStance stance, int? standing)
    {
        var usual = Of(stance);
        if (standing is null || standing == Of(TacticsStance.Stand).Height) return usual;
        if (standing <= 0) throw new InvalidDataException($"A standing height must be positive, got {standing}.");
        var height = stance == TacticsStance.Stand ? standing.Value : Math.Min(usual.Height, standing.Value);
        return new(height, usual.EyeHeight * height / usual.Height, usual.MetresPerSecond);
    }
}
