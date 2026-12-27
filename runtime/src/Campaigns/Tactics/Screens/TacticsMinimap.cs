using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>What of the mission is in sight, for whoever draws it small.</summary>
/// <param name="Middle">The place that is looked at.</param>
/// <param name="Edges">The corners of the ground in sight. None at eye level.</param>
/// <param name="IsShown">Whether the squad knows where somebody is.</param>
internal sealed record TacticsOutlook(TacticsSpot Middle, IReadOnlyList<TacticsSpot> Edges, Func<TacticsSoldier, bool> IsShown);

/// <summary>The small map in the display of the bar.</summary>
internal sealed partial class TacticsMinimap : Control
{
    private const float ZoomStep = 1.5f, NearestZoom = 3.4f, FarthestZoom = .4f;
    private static readonly Color View = Color.Color8(16, 16, 176), Friend = Colors.White, Enemy = Color.Color8(252, 0, 0), Neutral = Color.Color8(0, 252, 0);

    private readonly TacticsChart _chart;
    private readonly Texture2D _map, _dot;
    private TacticsPlay? _play;
    private TacticsOutlook? _outlook;
    private float _zoom = 1;

    /// <summary>The player wants to look there.</summary>
    internal event Action<TacticsSpot>? Sought;

    internal TacticsMinimap(TacticsPieces pieces, TacticsChart chart, Rect2 field)
    {
        (_chart, Position, Size, ClipContents) = (chart, field.Position, field.Size, true);
        (_map, _dot) = (NativeHold.Keep(ImageTexture.CreateFromImage(chart.Picture())), pieces.Art.Picture("misc/mmap/circle1"));
        AddChild(Key(pieces, "+", 4, () => Zoom(1)));
        AddChild(Key(pieces, "-", field.Size.Y - 11, () => Zoom(-1)));
    }

    /// <summary>These two have no picture of their own: they are written on the map.</summary>
    private static TacticsButton Key(TacticsPieces pieces, string sign, float top, Action pressed)
    {
        var nothing = new PlaceholderTexture2D { Size = Vector2.Zero };
        var key = new TacticsButton(nothing, nothing, new(12, 12)) { Position = new(204, top - 2), Labels = [new(pieces.Art.Type(TacticsFace.Monitor), sign, new(2, 1), TacticsInks.Plate)] };
        key.Pressed += pressed;
        return key;
    }

    internal void Zoom(int steps) => _zoom = Mathf.Clamp(_zoom * Mathf.Pow(ZoomStep, steps), FarthestZoom, NearestZoom);

    internal void Advance(TacticsPlay play, TacticsOutlook outlook)
    {
        (_play, _outlook) = (play, outlook);
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is not InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click || _outlook is null) return;
        Sought?.Invoke(_chart.SpotAt(_chart.At(_outlook.Middle) + (click.Position - Size / 2) / _zoom));
        AcceptEvent();
    }

    private Vector2 OnMap(TacticsSpot spot) => ((_chart.At(spot) - _chart.At(_outlook!.Middle)) * _zoom + Size / 2).Floor();

    public override void _Draw()
    {
        if (_play is null || _outlook is null) return;
        var corner = (Size / 2 - _chart.At(_outlook.Middle) * _zoom).Floor();
        DrawTextureRect(_map, new(corner, _map.GetSize() * _zoom), false);
        if (_outlook.Edges.Count > 0) DrawPolyline([.. _outlook.Edges.Append(_outlook.Edges[0]).Select(OnMap)], View, 1);
        foreach (var soldier in _play.Soldiers.Where(soldier => soldier.IsHere && _outlook.IsShown(soldier)))
            DrawTexture(_dot, OnMap(soldier.Spot) - _dot.GetSize() / 2, ColourOf(soldier));
    }

    private Color ColourOf(TacticsSoldier soldier)
    {
        if (soldier.Sheet.Player == TacticsPlay.Human) return Friend;
        return _play!.Command.Members.Any(member => _play.AreEnemies(member, soldier)) ? Enemy : Neutral;
    }
}
