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
    private readonly TacticsButton _up, _down;
    private readonly int _columns;
    private int _firstRow;

    internal TacticsShelf Shelf { get; set; }

    /// <param name="picked">Something was clicked on once, and <paramref name="used"/> twice.</param>
    internal TacticsPack(TacticsPieces pieces, TacticsHaul haul, TacticsShelf shelf, Rect2 field, Action<TacticsGear> picked, Action<TacticsGear> used)
    {
        (_pieces, _haul, Shelf, _picked, _used) = (pieces, haul, shelf, picked, used);
        (Position, Size, ClipContents) = (field.Position, field.Size, true);
        _columns = (int)(field.Size.X / FieldWide);
        AddChild(_up = pieces.Button("scrollu", field.Size.X - 11, 0, "Arrow", () => Turn(-1)));
        AddChild(_down = pieces.Button("scrolld", field.Size.X - 11, field.Size.Y - 9, "Arrow", () => Turn(1)));
    }

    private int LastRow => Math.Max(0, (Shelf.Things.Count + _columns - 1) / _columns - (int)(Size.Y / FieldTall));

    private void Turn(int rows) => _firstRow = Math.Clamp(_firstRow + rows, 0, LastRow);

    private TacticsGear? At(Vector2 place)
    {
        var column = (int)(place.X / FieldWide);
        return column < _columns ? Shelf.Things.ElementAtOrDefault(((int)(place.Y / FieldTall) + _firstRow) * _columns + column) : null;
    }

    public override void _Process(double delta)
    {
        // The things change under the player's hands and by what happens in the mission.
        Turn(0);
        (_up.Visible, _down.Visible) = (LastRow > 0, LastRow > 0);
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is not InputEventMouseButton { Pressed: true } button) return;
        if (button.ButtonIndex == MouseButton.WheelUp) Turn(-1);
        else if (button.ButtonIndex == MouseButton.WheelDown) Turn(1);
        else if (button.ButtonIndex == MouseButton.Left && At(button.Position) is { } gear) (button.DoubleClick ? _used : _picked)(gear);
    }

    public override Variant _GetDragData(Vector2 atPosition) => At(atPosition) is { } gear ? new TacticsLoad(Shelf, gear) : default(Variant);

    public override bool _CanDropData(Vector2 atPosition, Variant data) => data.AsGodotObject() is TacticsLoad load && load.From != Shelf;

    public override void _DropData(Vector2 atPosition, Variant data) => _haul.Move((TacticsLoad)data.AsGodotObject(), Shelf);

    public override void _Draw()
    {
        var type = _pieces.Art.Type(TacticsFace.Monitor);
        var held = TacticsLoad.In(GetViewport())?.Gear;
        var number = -_firstRow * _columns;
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
