namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A chest, a locker, or a thing that lies on the ground by itself.</summary>
/// <param name="lies">Whether it is only the things themselves. Then it is gone once they are.</param>
internal sealed class TacticsStore(int slot, string tag, TacticsSpot spot, bool lies)
{
    internal int Slot { get; } = slot;
    internal string Tag { get; } = tag;
    internal TacticsSpot Spot { get; } = spot;
    internal bool Lies { get; } = lies;
    internal bool IsLocked { get; set; }
    /// <summary>Whether somebody has looked into it.</summary>
    internal bool IsOpen { get; set; }
    /// <summary>What its lock takes from the skill of whoever picks it, in percent. Null when no skill opens it.</summary>
    internal int? Difficulty { get; init; }
    internal List<TacticsGear> Items { get; init; } = [];
}
