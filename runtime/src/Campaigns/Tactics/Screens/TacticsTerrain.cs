using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>A piece of the painted land with the squad and the places it knows. One dot of it is one dot of the interface.</summary>
internal sealed partial class TacticsTerrain : Control
{
    private const int NameTall = 10;
    private static readonly Color Unseen = new(0, 0, 0, .62f), Gone = new(TacticsInks.Start, .4f);

    private readonly TacticsJourney _journey;
    private readonly TacticsArt _art;
    private readonly Texture2D _map;
    private readonly Func<TacticsNode, string> _nameOf;
    private readonly Action<TacticsNode> _picked;
    // The upper left corner of what is seen, on the whole map.
    private Vector2 _corner;
    private Vector2 _position;

    /// <summary>Where the squad is going.</summary>
    private TacticsNode? Goal => _journey.HeadingFor;

    internal TacticsTerrain(TacticsJourney journey, TacticsArt art, Texture2D map, Func<TacticsNode, string> nameOf, Rect2 hole, Action<TacticsNode> picked)
    {
        (_journey, _art, _map, _nameOf, _picked) = (journey, art, map, nameOf, picked);
        (Position, Size, ClipContents) = (hole.Position, hole.Size, true);
        LookAt(journey.Place);
    }

    internal void LookAt(TacticsPlaceOnMap place)
    {
        Look(new Vector2(place.X, place.Y) - Size / 2);
        QueueRedraw(); // The squad keeps moving when the map reaches its edge.
    }

    /// <summary>Moves the view by so many dots.</summary>
    internal void Push(Vector2 dots) => Look(_position + dots);

    private void Look(Vector2 corner)
    {
        _position = corner.Clamp(Vector2.Zero, (_map.GetSize() - Size).Max(Vector2.Zero));
        if (_corner == _position.Floor()) return;
        _corner = _position.Floor();
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click && Pointed(click.Position) is { } place) _picked(place);
    }

    private TacticsNode? Pointed(Vector2 at)
    {
        var nearest = _journey.Open.MinBy(place => InView(place.Place!.Value).DistanceSquaredTo(at));
        return nearest is not null && InView(nearest.Place!.Value).DistanceTo(at) <= nearest.Radius ? nearest : null;
    }

    private Vector2 InView(TacticsPlaceOnMap place) => (new Vector2(place.X, place.Y) - _corner).Floor();

    public override void _Draw()
    {
        DrawTextureRectRegion(_map, new(Vector2.Zero, Size), new(_corner, Size));
        DrawUnseen();
        if (Goal is not null)
        {
            var from = InView(_journey.Place);
            foreach (var waypoint in _journey.Ahead)
            {
                var to = InView(waypoint);
                if (to != from)
                {
                    DrawLine(from, to, new Color(0, 0, 0, .74f), 4, true);
                    DrawLine(from, to, new Color(TacticsInks.Start, .94f), 1.5f, true);
                }
                from = to;
            }
        }
        foreach (var place in _journey.Done) DrawPlace(place, Gone);
        foreach (var place in _journey.Open) DrawPlace(place, TacticsInks.Start);
        if (Goal is { Place: { } goal }) DrawMark("dest", InView(goal), TacticsInks.Hurt);
        DrawMark(Goal is null ? "pos" : "moving", InView(_journey.Place), Goal is null ? TacticsInks.Screen : TacticsInks.Hurt);
    }

    /// <summary>Lays a shadow over what the squad has not seen. Neighbours in a row are one shadow.</summary>
    private void DrawUnseen()
    {
        var map = _journey.Map;
        for (var row = (int)_corner.Y / map.SquareSide; row < map.Rows && row * map.SquareSide < _corner.Y + Size.Y; row++)
        {
            var from = 0;
            for (var column = 0; column <= map.Columns; column++)
            {
                if (column < map.Columns && !_journey.Seen.Contains(row * map.Columns + column)) continue;
                if (column > from) DrawRect(new(new Vector2(from, row) * map.SquareSide - _corner, new((column - from) * map.SquareSide, map.SquareSide)), Unseen);
                from = column + 1;
            }
        }
    }

    private void DrawPlace(TacticsNode place, Color colour)
    {
        var at = InView(place.Place!.Value);
        DrawMark(place.Radius switch { <= 10 => "location10", <= 20 => "location20", <= 25 => "locationS", _ => "locationL" }, at, colour);
        var type = _art.Type(TacticsFace.Outlined);
        var name = _nameOf(place);
        type.Write(this, at + new Vector2(-type.Font.WidthOf(name) / 2, place.Radius + NameTall / 2), name, colour);
    }

    private void DrawMark(string name, Vector2 at, Color colour)
    {
        var mark = _art.Picture("misc/worldm/" + name);
        DrawTexture(mark, (at - mark.GetSize() / 2).Floor(), colour);
    }
}
