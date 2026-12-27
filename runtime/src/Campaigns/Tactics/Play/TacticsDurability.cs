namespace OpenNV.Runtime.Campaigns.Tactics.Play;

/// <summary>A breakable or vehicle that a trigger can count. Turning it off and destroying it are separate events.</summary>
/// <param name="health">Its initial hit points. Missing when neither current nor full health is known.</param>
internal sealed class TacticsDurability(int slot, string tag, TacticsSpot spot, int? health)
{
    internal int Slot { get; } = slot;
    internal string Tag { get; } = tag;
    internal TacticsSpot Spot { get; } = spot;
    internal int? HitPoints => Destroyed ? 0 : health;

    /// <summary>Whether it was destroyed during play. Its original condition comes from the mission.</summary>
    internal bool Destroyed { get; set; }
}
