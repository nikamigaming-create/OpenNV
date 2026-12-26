using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Presentation;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// The nature camera over the later games. OPENNV_WILDLIFE holds how many seconds to film. The flight's places say where to
/// look for life. The picture is black for a moment after every cut, while the land round the new place arrives.
/// </summary>
public sealed partial class FlightAudit : IWildlifeCountry
{
    // Metres.
    private const float ScreensWithin = 75, WidestPlant = 14, LowestPlant = .5f;
    private const int PicturesToArrive = 40;
    private readonly Dictionary<FalloutFormKey, (string Kind, float Tall, float Long)> _known = [];
    private readonly Dictionary<FalloutFormKey, WildlifeScreen?> _plants = [];
    private DirectionalLight3D? _daylight;

    Vector3 IWildlifeCountry.Sun => _daylight?.GlobalBasis.Z ?? new Vector3(1, 1, 0);

    WildlifeSighting[] IWildlifeCountry.Around(Vector3 eye) =>
    [
        .. _game.Living().Where(one => one.Body.GlobalPosition.DistanceTo(eye) < WildlifeWatch.Sight).Select(one =>
        {
            if (!_known.TryGetValue(one.Key, out var known))
            {
                var (tall, length) = SizeOf(one.Body);
                _known[one.Key] = known = (_game.KindOf(one.Key), tall, length);
            }
            return new WildlifeSighting(one.Key, known.Kind, one.Body.GlobalPosition, known.Tall, known.Long, one.Person, one.Foe is { } foe && foe != _game.PlayerKey ? foe : null, one.Dead);
        }),
    ];

    private static (float Tall, float Long) SizeOf(Node3D body)
    {
        var boxes = Shapes(body).Select(piece => piece.GlobalTransform * piece.GetAabb()).ToArray();
        if (boxes.Length == 0) return (1, 1);
        var whole = boxes.Aggregate((all, box) => all.Merge(box));
        return (Math.Clamp(whole.End.Y - body.GlobalPosition.Y, .3f, 6), Math.Clamp(Math.Max(whole.Size.X, whole.Size.Z), .4f, 6));
    }

    private static IEnumerable<GeometryInstance3D> Shapes(Node3D body) =>
        body.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().Where(piece => piece.IsVisibleInTree());

    // Bushes and branches stop no ray, but they hide an animal all the same.
    WildlifeScreen[] IWildlifeCountry.Screens(Vector3 eye)
    {
        var near = new List<WildlifeScreen>();
        foreach (var (key, node) in _game.Things())
        {
            if (node.GlobalPosition.DistanceTo(eye) > ScreensWithin) continue;
            if (!_plants.TryGetValue(key, out var plant)) _plants[key] = plant = ScreenOf(node);
            if (plant is { } screen) near.Add(screen);
        }
        return [.. near];
    }

    private static WildlifeScreen? ScreenOf(Node3D node)
    {
        var boxes = Shapes(node).Select(piece => piece.GlobalTransform * piece.GetAabb()).ToArray();
        if (boxes.Length == 0) return null;
        var whole = boxes.Aggregate((all, box) => all.Merge(box));
        return whole.Size.Y < LowestPlant || Math.Max(whole.Size.X, whole.Size.Z) > WidestPlant ? null : new WildlifeScreen(whole.GetCenter(), whole.Size / 2);
    }

    bool IWildlifeCountry.Open(Vector3 eye, Vector3 at)
    {
        using var ray = NativeRays.Between(eye, at.MoveToward(eye, 1.2f));
        return GetViewport().World3D.DirectSpaceState.IntersectRay(ray).Count == 0;
    }

    float IWildlifeCountry.Floor(Vector3 at, float otherwise)
    {
        using var ray = NativeRays.Between(at with { Y = at.Y + 60 }, at with { Y = at.Y - 400 });
        return GetViewport().World3D.DirectSpaceState.IntersectRay(ray).TryGetValue("position", out var hit) ? hit.AsVector3().Y : otherwise;
    }

    private async Task FilmWildlife(double length, Vector3[] places)
    {
        _daylight = GetTree().Root.FindChildren("*", "DirectionalLight3D", true, false).OfType<DirectionalLight3D>().Where(light => light.IsVisibleInTree()).MaxBy(light => light.LightEnergy);
        var camera = GetViewport().GetCamera3D();
        var watch = new WildlifeWatch(this, camera.GlobalPosition + Vector3.Up * 20, places);
        var lens = new WildlifeLens();
        WildlifeLens.Prepare();
        var curtain = Curtain();
        var hidden = PicturesToArrive;
        for (var seconds = 0.0; seconds < length;)
        {
            await Frames(1);
            if (GetTree().Paused)
            {
                Answer();
                continue;
            }
            // While the curtain is down the camera waits where it is, and life goes on.
            var delta = (float)Math.Min(.1, GetProcessDeltaTime());
            var view = watch.Advance(hidden > 0 ? 0 : delta);
            _game.Flight.Place(view.Eye, view.Look);
            lens.Point(camera, view);
            if (watch.Cut is { } cut)
            {
                GD.Print($"OPENNV_WILDLIFE_SHOT frame={Engine.GetFramesDrawn()} at={seconds:f1}s {cut}");
                if (cut.StartsWith("cut", StringComparison.Ordinal)) hidden = PicturesToArrive;
            }
            curtain.Visible = hidden > 0;
            if (hidden > 0) hidden--; else seconds += delta;
        }
        GD.Print($"OPENNV_FLIGHT_PASS wildlife {string.Join(", ", watch.Shown.Select(kind => $"{kind.Key}:{kind.Value}"))}");
    }

    private ColorRect Curtain()
    {
        var front = new CanvasLayer { Layer = 100 };
        var curtain = new ColorRect { Color = Colors.Black };
        curtain.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        front.AddChild(curtain);
        AddChild(front);
        return curtain;
    }
}
