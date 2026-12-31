using Godot;
using System.Text.Json;

public partial class Atlas
{
    private bool levels;
    private int lastLevel = -1;

    // Four frames at each pose. The first ones settle the renderer after a cut.
    // All poses share one location. In particular, an obstructed view is kept.
    private void LevelView()
    {
        if (frame >= filmFrames) return;
        int stop = frame / 24;
        int view = frame % 24 / 4;
        var (name, spot) = stops[stop];
        if (activeStop != stop)
        {
            var point = new Vector2(spot.X, spot.Y);
            if (current != null && point.DistanceSquaredTo(loadedCenter) > .000001f) Page(point);
            activeStop = stop;
        }
        var center = new Vector3(spot.X, 0, -spot.Y) * Metres;
        float terrain = Floor(center, float.NaN);
        float surface = SurfaceFloor(center, float.NaN);
        if (!float.IsFinite(surface)) throw new InvalidDataException($"No surface for {name}");
        if (country.Side == 65)
        {
            var probe = new Vector3(center.X, -center.Z, surface + 1) / Units;
            if (streets.Below(probe, terrain / Units) is { } h) surface = Math.Max(surface, h * Units);
        }
        center.Y = surface;
        var forward = Vector3.Forward.Rotated(Vector3.Up, surveyHeading);
        var focus = center + Vector3.Up * 1.65f;
        var eye = focus;
        var target = focus;
        switch (view)
        {
            case 0:
                eye += Vector3.Up * (Metres * 2.4f) - forward * (Metres * .03f);
                break;
            case 1:
                eye += Vector3.Up * (Metres * .72f) - forward * (Metres * .65f);
                break;
            case 2:
                eye += Vector3.Up * 6 - forward * 12;
                break;
            default:
                target += forward.Rotated(Vector3.Up, (view - 3) * Mathf.Tau / 3) * 10 + Vector3.Down;
                break;
        }
        camera.Attributes = null;
        camera.Fov = view < 3 ? 52 : 64;
        float scale = mapScale / Metres;
        camera.Near = (view < 2 ? 1 : .05f) * scale;
        camera.Far = mapScale * 48;
        camera.LookAtFromPosition(eye * scale, target * scale);
        if (lastLevel != frame / 4)
        {
            lastLevel = frame / 4;
            GD.Print("Level " + JsonSerializer.Serialize(new
            {
                stop,
                view,
                name,
                frame,
                cell = new[] { spot.X, spot.Y },
                terrain,
                surface,
                eye = new[] { eye.X, eye.Y, eye.Z },
                target = new[] { target.X, target.Y, target.Z }
            }));
        }
    }
}
