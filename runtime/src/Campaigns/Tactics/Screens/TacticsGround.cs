using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The world behind an open inventory. What is dropped on it falls at the feet of whoever carried it.</summary>
internal sealed partial class TacticsGround : Control
{
    // Far more than any window shows beside the interface, but not the bar.
    private const float Beyond = 4000;

    private readonly TacticsHaul _haul;
    private readonly Func<TacticsShelf> _feet;

    internal TacticsGround(TacticsHaul haul, Func<TacticsShelf> feet)
    {
        (_haul, _feet) = (haul, feet);
        (Position, Size) = (new(-Beyond, -Beyond), new(2 * Beyond, Beyond + TacticsBar.Top));
    }

    public override bool _CanDropData(Vector2 atPosition, Variant data) => data.AsGodotObject() is TacticsLoad;

    public override void _DropData(Vector2 atPosition, Variant data) => _haul.Move((TacticsLoad)data.AsGodotObject(), _feet());
}
