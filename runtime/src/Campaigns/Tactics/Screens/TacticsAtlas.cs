using Godot;
using OpenNV.Runtime.Campaigns.Tactics.Content;
using OpenNV.Runtime.Campaigns.Tactics.Play;
using OpenNV.Runtime.Campaigns.Tactics.Views;
using OpenNV.Runtime.Formats.Tactics;

namespace OpenNV.Runtime.Campaigns.Tactics.Screens;

/// <summary>The world map, on which the squad goes from one mission to the next.</summary>
internal sealed partial class TacticsAtlas : TacticsPane
{
    // The game's own pace is not written in its files. This one crosses the first part of the story in a few seconds.
    private const float DotsEachSecond = 220;
    private const float PushedEachSecond = 600;
    private const string CampaignFile = "campaigns/bos.cam", Names = "generic_mission";

    private readonly TacticsJourney _journey;
    private readonly TacticsTerrain _terrain;
    private readonly TacticsRows _places;
    private readonly Action<TacticsPointing> _point;
    private readonly TacticsRoads _roads;

    /// <summary>The squad has come to a place and goes in.</summary>
    internal event Action<TacticsNode>? Arrived;

    /// <param name="map">The painted map, as <see cref="Paint"/> made it.</param>
    /// <param name="point">Tells what the mouse means.</param>
    internal TacticsAtlas(TacticsPieces pieces, TacticsJourney journey, TacticsRoads roads, Texture2D map, Action<TacticsPointing> point, Action openMenu) : base(pieces, "back/WorldMap", 0, 0, openMenu)
    {
        (_journey, _roads, _point) = (journey, roads, point);
        journey.CheckTrip(roads);
        _terrain = Put(new TacticsTerrain(journey, pieces.Art, map, NameOf, new(26, 15, 605, 565), Go));
        foreach (var (corner, left, top) in new[] { ("tl", 24, 13), ("tr", 587, 13), ("bl", 24, 539), ("br", 587, 539) }) Put(pieces.Picture("back/wm_" + corner, left, top));
        _places = Put(new TacticsRows(pieces, new(656, 128, 126, 240), 11, 0, topic => Go(_journey.Open.First(place => place.Name == topic.Key))));
        Put(pieces.Knob("small", 658, 384, pieces.Text("worldMap_menu"), openMenu));
        ListPlaces();
    }

    /// <summary>Puts the pictures of all squares together. This takes a while and can be done away from the main thread.</summary>
    internal static Image Paint(TacticsInstall install, TacticsCampaign campaign)
    {
        const int Channels = 4;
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
        return Image.CreateFromData(wide, tall, false, Image.Format.Rgba8, dots);
    }

    private string NameOf(TacticsNode place) => Pieces.Text(Names, place.Name!);

    private void ListPlaces() => _places.Show([.. _journey.Open.Select(place => new TacticsRow(new(Names, place.Name!), NameOf(place), IsSpecial: place == _journey.HeadingFor))]);

    /// <summary>Sends the squad on its way.</summary>
    internal void Go(TacticsNode place)
    {
        _journey.BeginTrip(_roads, place);
        _terrain.QueueRedraw();
        ListPlaces();
    }

    public override void _Process(double delta)
    {
        var edge = EdgeUnderMouse();
        _point(edge == Vector2I.Zero ? TacticsPointing.Plain : TacticsGlance.Pushing(edge));
        if (_journey.HeadingFor is null) _terrain.Push((Keys() + edge) * PushedEachSecond * (float)delta);
        else Travel(DotsEachSecond * TacticsProvince.Scale * delta);
    }

    public override void _ExitTree() => _point(TacticsPointing.Plain);

    private void Travel(double metres)
    {
        var arrived = _journey.AdvanceTrip(metres);
        _terrain.LookAt(_journey.Place);
        if (arrived is not null) Arrived?.Invoke(arrived);
    }

    private static Vector2 Keys() => new(Held(Key.Right) - Held(Key.Left), Held(Key.Down) - Held(Key.Up));

    private static int Held(Key key) => Input.IsKeyPressed(key) ? 1 : 0;

    private Vector2I EdgeUnderMouse()
    {
        var (mouse, last) = (GetViewport().GetMousePosition(), GetViewportRect().Size - Vector2.One);
        return new((mouse.X >= last.X ? 1 : 0) - (mouse.X <= 0 ? 1 : 0), (mouse.Y >= last.Y ? 1 : 0) - (mouse.Y <= 0 ? 1 : 0));
    }
}
