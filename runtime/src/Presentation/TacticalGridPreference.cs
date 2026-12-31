namespace OpenNV.Runtime;

internal enum TacticalGridMode { Radius, Off, On }

// Presentation preference only. Changing it cannot change the play field,
// actor scale, stride, selection or movement cost in any campaign.
internal sealed class TacticalGridPreference
{
    internal TacticalGridMode Mode { get; private set; } = TacticalGridMode.Radius;
    internal int Rings { get; private set; } = 2;
    internal bool Visible => Mode != TacticalGridMode.Off;
    internal int Limit => Mode switch { TacticalGridMode.Off => -1, TacticalGridMode.Radius => Rings, _ => int.MaxValue };
    internal string Label => Mode == TacticalGridMode.Radius ? $"Radius {Rings}" : Mode.ToString();

    internal void Cycle() => Mode = Mode switch
    {
        TacticalGridMode.Radius => TacticalGridMode.Off,
        TacticalGridMode.Off => TacticalGridMode.On,
        _ => TacticalGridMode.Radius
    };

    internal void Resize(int change)
    {
        Rings = Math.Clamp(Rings + change, 1, 6);
        Mode = TacticalGridMode.Radius;
    }
}
