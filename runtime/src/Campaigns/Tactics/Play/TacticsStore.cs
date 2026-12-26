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
    /// <summary>What its lock adds to the skill of whoever picks it, in percent.</summary>
    internal int Ease { get; init; }
    internal List<TacticsItem> Items { get; init; } = [];
}
