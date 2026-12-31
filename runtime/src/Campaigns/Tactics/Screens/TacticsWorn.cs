using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The hollow in the plate where the armour lies that somebody wears.</summary>
internal sealed partial class TacticsWorn : Control
{
    private readonly TacticsPieces _pieces;
    private readonly TacticsHaul _haul;

    internal required TacticsShelf Shelf { get; set; }

    internal TacticsWorn(TacticsPieces pieces, TacticsHaul haul)
    {
        (_pieces, _haul) = (pieces, haul);
        (Position, Size) = (new(220, 334), new(142, 66));
    }

    public override void _Process(double delta) => QueueRedraw();

    public override Variant _GetDragData(Vector2 atPosition) => Shelf.Things is [var worn] ? new TacticsLoad(Shelf, worn) : default(Variant);

    public override bool _CanDropData(Vector2 atPosition, Variant data) => data.AsGodotObject() is TacticsLoad;

    public override void _DropData(Vector2 atPosition, Variant data) => _haul.Move((TacticsLoad)data.AsGodotObject(), Shelf);

    public override void _Draw()
    {
        if (Shelf.Things is [var worn] && worn != TacticsLoad.In(GetViewport())?.Gear) _pieces.Art.Item(worn.Kind.Sprite, large: true)?.DrawInMiddle(this, Size / 2);
    }
}
