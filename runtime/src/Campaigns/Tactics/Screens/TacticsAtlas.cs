using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Formats.Tactics;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The world map, on which the squad goes from one mission to the next.</summary>
internal sealed partial class TacticsAtlas : Control
{
    // The game's own pace is not written in its files. This one crosses the first part of the story in a few seconds.
    private const float DotsEachSecond = 220;
    private const int NameSize = 15;
    private const string CampaignFile = "campaigns/bos.cam";

    private readonly TacticsJourney _journey;
    private readonly Func<string, string> _nameOf;
    private readonly Texture2D _map;
    private readonly Texture2D? _placeMark, _squadMark;
    private TacticsNode? _target;

    /// <summary>The squad has come to a place and goes in.</summary>
    internal event Action<TacticsNode>? Arrived;

    /// <param name="map">The painted map, as <see cref="Paint"/> made it.</param>
    /// <param name="nameOf">What a place is called, by its key.</param>
    internal TacticsAtlas(TacticsJourney journey, Image map, TacticsArt art, Func<string, string> nameOf, Action<string> ask)
    {
        (_journey, _nameOf) = (journey, nameOf);
        _map = NativeHold.Keep(ImageTexture.CreateFromImage(map));
        (_placeMark, _squadMark) = (art.Picture("misc/worldm/locationS"), art.Picture("misc/worldm/pos"));
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        var keys = new HBoxContainer { Position = new(16, 12) };
        keys.AddThemeConstantOverride("separation", 10);
        foreach (var (text, function) in new[] { ("Save", "save"), ("Load", "load"), ("Leave", "leave") }) keys.AddChild(TacticsMakeshift.Key(text, () => ask(function), 17));
        AddChild(keys);
    }

    /// <summary>Puts the pictures of all squares together. This takes a while and can be done away from the main thread.</summary>
    internal static Image Paint(TacticsInstall install, TacticsCampaign campaign)
    {
        const int Smaller = 2, Channels = 4;
        var (wide, tall) = (campaign.Columns * campaign.SquareSide, campaign.Rows * campaign.SquareSide);
        var dots = new byte[wide * tall * Channels];
        var reader = new TacticsReader(install.Read(CampaignFile), CampaignFile);
        for (var number = 0; number < campaign.Squares.Count; number++)
        {
            reader.Position = campaign.Squares[number].PictureAt;
            var picture = TacticsPicture.Read(reader);
            var left = number % campaign.Columns * campaign.SquareSide;
            var top = number / campaign.Columns * campaign.SquareSide;
            var length = Math.Min(picture.Width, campaign.SquareSide) * Channels;
            for (var row = 0; row < Math.Min(picture.Height, campaign.SquareSide); row++)
                picture.Rgba.AsSpan(row * picture.Width * Channels, length).CopyTo(dots.AsSpan(((top + row) * wide + left) * Channels));
        }
        var map = Image.CreateFromData(wide, tall, false, Image.Format.Rgba8, dots);
        map.Resize(wide / Smaller, tall / Smaller, Image.Interpolation.Lanczos);
        return map;
    }

    private float Shrink => Math.Min(Size.X / (_journey.Map.Columns * _journey.Map.SquareSide), Size.Y / (_journey.Map.Rows * _journey.Map.SquareSide));

    private Vector2 MapSize => new Vector2(_journey.Map.Columns, _journey.Map.Rows) * _journey.Map.SquareSide * Shrink;

    private Vector2 Corner => (Size - MapSize) / 2;

    private Vector2 OnScreen(TacticsPlaceOnMap place) => Corner + new Vector2(place.X, place.Y) * Shrink;

    public override void _Process(double delta)
    {
        if (_target is { Place: { } goal } target)
        {
            var (here, there) = (new Vector2(_journey.Place.X, _journey.Place.Y), new Vector2(goal.X, goal.Y));
            var next = here.MoveToward(there, DotsEachSecond * (float)delta);
            _journey.MoveTo(new(next.X, next.Y));
            if (next == there)
            {
                _target = null;
                Arrived?.Invoke(target);
            }
        }
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent happening)
    {
        if (happening is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } click && Pointed(click.Position) is { } place) Go(place);
    }

    /// <summary>Sends the squad on its way.</summary>
    internal void Go(TacticsNode place) => _target = place;

    private TacticsNode? Pointed(Vector2 at)
    {
        const float Near = 22;
        var nearest = _journey.Open.MinBy(place => OnScreen(place.Place!.Value).DistanceSquaredTo(at));
        return nearest is not null && OnScreen(nearest.Place!.Value).DistanceTo(at) <= Near ? nearest : null;
    }

    public override void _Draw()
    {
        DrawRect(new(Vector2.Zero, Size), Colors.Black);
        DrawTextureRect(_map, new(Corner, MapSize), false);
        DrawUnseen();
        foreach (var place in _journey.Done) DrawPlace(place, TacticsMakeshift.Pale);
        var pointed = Pointed(GetLocalMousePosition());
        foreach (var place in _journey.Open) DrawPlace(place, place == pointed ? TacticsMakeshift.Bright : place.IsBunker ? TacticsMakeshift.Good : TacticsMakeshift.Ink);
        DrawMark(_squadMark, OnScreen(_journey.Place), TacticsMakeshift.Bright);
    }

    /// <summary>Lays a shadow over what the squad has not seen. Neighbours in a row are one shadow.</summary>
    private void DrawUnseen()
    {
        var shadow = new Color(0, 0, 0, .62f);
        var map = _journey.Map;
        var side = map.SquareSide * Shrink;
        for (var row = 0; row < map.Rows; row++)
        {
            var from = 0;
            for (var column = 0; column <= map.Columns; column++)
            {
                if (column < map.Columns && !_journey.Seen.Contains(row * map.Columns + column)) continue;
                if (column > from) DrawRect(new(Corner + new Vector2(from, row) * side, new((column - from) * side, side)), shadow);
                from = column + 1;
            }
        }
    }

    private void DrawPlace(TacticsNode place, Color colour)
    {
        var at = OnScreen(place.Place!.Value);
        DrawMark(_placeMark, at, colour);
        var font = GetThemeDefaultFont();
        var name = _nameOf(place.Name!);
        DrawStringOutline(font, at + new Vector2(12, 5), name, HorizontalAlignment.Left, -1, NameSize, 6, Colors.Black);
        DrawString(font, at + new Vector2(12, 5), name, HorizontalAlignment.Left, -1, NameSize, colour);
    }

    private void DrawMark(Texture2D? mark, Vector2 at, Color colour)
    {
        if (mark is null) DrawCircle(at, 6, colour);
        else DrawTexture(mark, at - mark.GetSize() / 2);
    }
}
