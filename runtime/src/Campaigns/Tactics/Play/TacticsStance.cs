namespace OpenNV.Runtime.Campaigns.Tactics.Play;

internal enum TacticsStance { Stand, Crouch, Prone }

/// <summary>How tall somebody is in a stance and how fast they get along in it.</summary>
/// <param name="Height">In the game's units.</param>
/// <param name="EyeHeight">From where they look and shoot, in the game's units.</param>
/// <param name="MetresPerSecond">The game's sprites say how far each picture of a walk moves on, and show ten of them in a second.</param>
internal sealed record TacticsBearing(int Height, float EyeHeight, float MetresPerSecond)
{
    internal const float RunMetresPerSecond = 5;

    private static readonly TacticsBearing[] All = [new(8, 6.5f, 1.4f), new(5, 4, .9f), new(3, 1.5f, .75f)];

    internal static TacticsBearing Of(TacticsStance stance) => All[(int)stance];
}
