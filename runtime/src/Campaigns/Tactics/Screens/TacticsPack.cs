using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>Things in columns, to be dragged from here and to here.</summary>
internal sealed partial class TacticsPack : Control
{
    // How the fields lie from the upper left corner on, and where in one the number of a heap stands.
    private const float FieldWide = 67, FieldTall = 37;
    private static readonly Vector2 CountAt = new(41, 30);

    private readonly TacticsPieces _pieces;
    private readonly TacticsHaul _haul;
    private readonly Action<TacticsGear> _picked, _used;
    private readonly TacticsArrows _arrows;
    private readonly int _columns;

    internal TacticsShelf Shelf { get; set; }

    /// <param name="picked">Something was clicked on once, and <paramref name="used"/> twice.</param>
    internal TacticsPack(TacticsPieces pieces, TacticsHaul haul, TacticsShelf shelf, Rect2 field, Action<TacticsGear> picked, Action<TacticsGear> used)
    {
        (_pieces, _haul, Shelf, _picked, _used) = (pieces, haul, shelf, picked, used);
        (Position, Size, ClipContents) = (field.Position, field.Size, true);
        _columns = (int)(field.Size.X / FieldWide);
        AddChild(_arrows = new(pieces, field.Size.X - TacticsArrows.One.X, field.Size.Y, 1, QueueRedraw));
    }

    private TacticsGear? At(Vector2 place)
    {
        var column = (int)(place.X / FieldWide);
        return column < _columns ? Shelf.Things.ElementAtOrDefault(((int)(place.Y / FieldTall) + _arrows.First) * _columns + column) : null;
    }

    public override void _Process(double delta)
    {
        // The things change under the player's hands and by what happens in the mission.
        _arrows.Fit((Shelf.Things.Count + _columns - 1) / _columns, (int)(Size.Y / FieldTall));
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (_arrows.Turn(happening)) return;
        if (happening is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click && At(click.Position) is { } gear) (click.DoubleClick ? _used : _picked)(gear);
    }

    public override Variant _GetDragData(Vector2 atPosition) => At(atPosition) is { } gear ? new TacticsLoad(Shelf, gear) : default(Variant);

    public override bool _CanDropData(Vector2 atPosition, Variant data) => data.AsGodotObject() is TacticsLoad load && load.From != Shelf;

    public override void _DropData(Vector2 atPosition, Variant data) => _haul.Move((TacticsLoad)data.AsGodotObject(), Shelf);

    public override void _Draw()
    {
        var type = _pieces.Art.Type(TacticsFace.Monitor);
        var held = TacticsLoad.In(GetViewport())?.Gear;
        var number = -_arrows.First * _columns;
        foreach (var gear in Shelf.Things)
        {
            var corner = new Vector2(number % _columns * FieldWide, number / _columns * FieldTall);
            if (number >= 0 && gear != held)
            {
                _pieces.Art.Item(gear.Kind.Sprite, large: false)?.Draw(this, corner + new Vector2(0, FieldTall - 1));
                if (gear.Count > 1) type.Write(this, corner + CountAt, $"x {gear.Count}", TacticsInks.Screen);
            }
            number++;
        }
    }
}
