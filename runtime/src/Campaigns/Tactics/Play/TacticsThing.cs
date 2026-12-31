namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A switch, a lamp or a machine that is on or off, and that triggers look at or set.</summary>
/// <param name="hand">Whether people can throw it themselves, and what they need for that.</param>
internal sealed class TacticsThing(int slot, string tag, TacticsSpot spot, TacticsLever? hand)
{
    internal int Slot { get; } = slot;
    internal string Tag { get; } = tag;
    internal TacticsSpot Spot { get; } = spot;
    internal TacticsLever? Lever { get; } = hand;
    internal bool IsOn { get; set; }
}

/// <param name="KeyTag">The tag of the thing without which it does not move. Empty when it moves for everybody.</param>
/// <param name="Difficulty">What it takes from the skill of science, in percent. Null when it needs no skill.</param>
internal sealed record TacticsLever(string KeyTag, int? Difficulty);
