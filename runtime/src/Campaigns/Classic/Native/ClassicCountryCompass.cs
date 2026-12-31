using Godot;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>A strip that shows which way the player looks, and where known places lie from there.</summary>
internal sealed partial class ClassicCountryCompass : Control
{
    private const int Wide = 300, Tall = 30;
    private const float Seen = Mathf.Pi * .62f;
    private ClassicOwnedFont _font = null!;
    private ClassicPlayerSession _player = null!;
    private ClassicCountry _country = null!;
    private (string Name, Vector2 At)[] _known = [];
    private double _again;
    private static readonly Color Green = new("86f498");

    internal void Configure(ClassicArtCache art, ClassicPlayerSession player, ClassicCountry country)
    {
        Name = "ClassicCountryCompass";
        (_player, _country) = (player, country);
        _font = new(art.Read("font1.aaf"), art.Read("color.pal"), 992);
        TextureFilter = TextureFilterEnum.Nearest;
        MouseFilter = MouseFilterEnum.Ignore;
        Size = new(Wide, Tall + 26);
    }

    public override void _Process(double delta)
    {
        var view = ClassicCanvas.Bounds(this).Size;
        var scale = Math.Min(view.X / 640, Math.Max(1, view.Y / 480));
        Scale = Vector2.One * scale;
        Position = new((view.X - Wide * scale) / 2, 10 * scale);
        if ((_again -= delta) <= 0)
        {
            _again = 1;
            _known = [.. _player.KnownPlaces().Where(stop => stop is { X: not null, Y: not null }).GroupBy(stop => (stop.X, stop.Y)).Select(group => (group.First().Area, new Vector2(group.Key.X!.Value, group.Key.Y!.Value)))];
        }
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (GetViewport().GetCamera3D() is not { } camera) return;
        var look = -camera.GlobalBasis.Z;
        if (new Vector2(look.X, look.Z).Length() < .05f) look = camera.GlobalBasis.Y;
        float Bearing(Vector2 ground) => Mathf.Atan2(ground.Dot(ClassicCountryMap.East), -ground.Dot(ClassicCountryMap.South));
        var facing = Bearing(new(look.X, look.Z));
        var at = _country.MapPoint(camera.GlobalPosition);
        float? Place(float bearing)
        {
            var off = Mathf.AngleDifference(facing, bearing);
            return Math.Abs(off) > Seen / 2 ? null : Wide / 2f + off / Seen * Wide;
        }
        DrawRect(new(0, 8, Wide, 1), Green with { A = .75f });
        DrawRect(new(Wide / 2 - 1, 3, 2, 10), Green);
        for (var tick = 0; tick < 24; tick++) if (Place(tick * Mathf.Tau / 24) is { } x) DrawRect(new(x, tick % 6 == 0 ? 4 : 6, 1, tick % 6 == 0 ? 8 : 4), Green with { A = .8f });
        foreach (var (letter, turn) in new[] { ("N", 0f), ("E", .25f), ("S", .5f), ("W", .75f) }) if (Place(turn * Mathf.Tau) is { } x) _font.Draw(this, letter, new Rect2(x - 10, 13, 20, 11), HorizontalAlignment.Center);
        (string Name, float Far, float Off)? nearest = null;
        foreach (var (name, spot) in _known)
        {
            var off = (spot - at) * ClassicCountryMap.Metres;
            if (off.Length() < 40 || Place(Mathf.Atan2(off.X, -off.Y)) is not { } x) continue;
            DrawColoredPolygon([new(x - 3, 0), new(x + 3, 0), new(x, 6)], Green with { A = off.Length() < 900 ? 1 : .5f });
            if (nearest is null || Math.Abs(x - Wide / 2f) < nearest.Value.Off) nearest = (name, off.Length(), Math.Abs(x - Wide / 2f));
        }
        if (nearest is { Off: < 26 } town) _font.Draw(this, $"{town.Name}  {Mathf.RoundToInt(town.Far / 10) * 10} m", new Rect2(0, 25, Wide, 12), HorizontalAlignment.Center);
    }
}
