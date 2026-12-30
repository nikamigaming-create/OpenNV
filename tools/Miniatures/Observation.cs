using Godot;

using OpenNV.Runtime.Tools;

public partial class Atlas : IWildlifeCountry
{
    private bool observing;
    private WildlifeWatch? watch;
    private readonly WildlifeLens lens = new();
    private readonly Dictionary<Vector2I, List<WildlifeScreen>> screens = [];
    private readonly Dictionary<Node3D, Vector2> bodySize = [];
    private float elapsed;

    private int frame;
    private int filmFrames;
    private int filmRate = 24;
    private System.Diagnostics.Process? encoder;

    private void BeginObservation(string[] args)
    {
        EndFollow();
        if (roaming) SetRoaming(false);
        observing = true;
        elapsed = 0;
        var at = focus * Metres;
        var direction = new Vector3(-.75f, 0, .66f);
        watch = stops.Count == 1 && (residents.Count > 0 || island.Count > 0) ?
            new WildlifeWatch(this, at - direction * 125 + Vector3.Up * 35, [at + direction * 55, at - direction * 55]) : null;
        if (watch == null) PrepareRoute();
        caption.Visible = false;
        if (status != null) status.Visible = false;
        if (!args.Contains("--film")) return;
        filmRate = args.Contains("--60fps") ? 60 : 24;
        filmFrames = Math.Max(22, stops.Count * 11) * filmRate;
        var size = GetViewport().GetVisibleRect().Size;
        var start = new System.Diagnostics.ProcessStartInfo("ffmpeg",
            $"-loglevel error -n -f rawvideo -pixel_format rgb24 -video_size {(int)size.X}x{(int)size.Y} -framerate {filmRate} -i pipe:0 -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p observation.mp4")
        {
            UseShellExecute = false,
            RedirectStandardInput = true,
            CreateNoWindow = true,
            WorkingDirectory = ProjectSettings.GlobalizePath("res://.godot/")
        };
        encoder = System.Diagnostics.Process.Start(start) ?? throw new IOException("ffmpeg");
        RenderingServer.FramePostDraw += RecordFrame;
    }

    private void RecordFrame()
    {
        if (encoder == null || frame >= filmFrames) return;
        try
        {
            using var picture = GetViewport().GetTexture().GetImage();
            picture.Convert(Image.Format.Rgb8);
            encoder.StandardInput.BaseStream.Write(picture.GetData());
            if (++frame >= filmFrames) GetTree().Quit();
        }
        catch (IOException e) { GD.PushError(e.Message); GetTree().Quit(1); }
    }

    private void CloseFilm()
    {
        if (encoder == null) return;
        RenderingServer.FramePostDraw -= RecordFrame;
        encoder.StandardInput.Close();
        encoder.WaitForExit();
        if (encoder.ExitCode != 0) GD.PushError("Encoding failed");
        encoder.Dispose();
        encoder = null;
    }


    private Landscape country = null!;
    private readonly List<KeyValuePair<string, (float X, float Y)>> stops = [];
    private float Metres => country.Side == 65 ? 8192 * Units : 4096 * Units;
    private Vector3[] positions = [], aims = [];
    private float[] heights = [];

    private float Floor(Vector3 point, float fallback)
    {
        float x = point.X / Metres, y = -point.Z / Metres;
        int a = Mathf.FloorToInt(x), b = Mathf.FloorToInt(y), n = country.Side - 1;
        if (!country.Tiles.TryGetValue((a, b), out var tile) && country.Surroundings?.Tiles.TryGetValue((a, b), out tile) != true)
            return fallback;
        return tile![Mathf.RoundToInt((y - b) * n) * (n + 1) + Mathf.RoundToInt((x - a) * n)] * Metres;
    }

    float IWildlifeCountry.Floor(Vector3 point, float fallback) => Floor(point, fallback);
    Vector3 IWildlifeCountry.Sun => new Vector3(-.4f, .74f, .6f).Normalized();
    WildlifeScreen[] IWildlifeCountry.Screens(Vector3 eye) =>
        screens.Values.SelectMany(group => group).Where(screen => screen.Middle.DistanceSquaredTo(eye) < 75 * 75).ToArray();
    private void RegisterScreen(ArrayMesh mesh, Transform3D placement, Vector2I cell = default)
    {
        var box = placement * mesh.GetAabb();
        var half = box.Size * (Metres * .5f);
        if (half.Y < .25f || Math.Max(half.X, half.Z) > 7) return;
        if (!screens.TryGetValue(cell, out var group)) screens[cell] = group = [];
        group.Add(new(box.GetCenter() * Metres, half));
    }
    bool IWildlifeCountry.Open(Vector3 eye, Vector3 at)
    {
        for (int i = 1; i < 16; i++)
        {
            var p = eye.Lerp(at, i / 16f);
            if (Floor(p, p.Y - 1) > p.Y) return false;
        }
        if (population == null) return true;
        using var query = PhysicsRayQueryParameters3D.Create(eye, at.MoveToward(eye, 1.2f), 1);
        return GetWorld3D().DirectSpaceState.IntersectRay(query).Count == 0;
    }
    WildlifeSighting[] IWildlifeCountry.Around(Vector3 eye)
    {
        var sightings = new List<WildlifeSighting>();
        foreach (var body in residents.Values.Cast<Node3D>().Concat(island.Select(i => i.Root)))
        {
            if (!body.Visible) continue;
            var point = body.GlobalPosition * (Metres / mapScale);
            if (point.DistanceTo(eye) >= WildlifeWatch.Sight) continue;
            if (!bodySize.TryGetValue(body, out var size))
            {
                var pieces = body.FindChildren("*", "GeometryInstance3D", true, false)
                    .OfType<GeometryInstance3D>().Where(piece => piece.IsVisibleInTree())
                    .Select(piece => piece.GlobalTransform * piece.GetAabb()).ToArray();
                if (pieces.Length == 0) continue;
                var bounds = pieces.Aggregate((box, piece) => box.Merge(piece));
                float units = Metres / mapScale;
                size = new(Math.Clamp((bounds.End.Y - body.GlobalPosition.Y) * units, .3f, 6),
                    Math.Clamp(Math.Max(bounds.Size.X, bounds.Size.Z) * units, .4f, 6));
                bodySize.Add(body, size);
            }
            sightings.Add(new(body, "resident", point, size.X, size.Y, true, null, false));
        }
        return sightings.ToArray();
    }

    // An itinerary supplies the same eye, subject and field height samples as LandShot.
    private void PrepareRoute()
    {
        int count = Math.Max(22, stops.Count * 11) * 24;
        positions = new Vector3[count];
        aims = new Vector3[count];
        heights = new float[count];
        var towns = stops.Select(stop =>
        {
            var p = new Vector3(stop.Value.X, 0, -stop.Value.Y) * Metres;
            return p with { Y = Floor(p, 0) };
        }).ToArray();
        for (int i = 0; i < count; i++)
        {
            float time = i / 24f;
            int next = Math.Min((int)(time / 11), towns.Length - 1);
            float local = time - next * 11;
            float t = Mathf.SmoothStep(0, 6, local);
            var from = next == 0 ? (country.Side == 65 ? center * Metres : towns[0]) : towns[next - 1];
            float angle = -.85f + time * .032f;
            float rise = Mathf.Sin(Mathf.Pi * t);
            var aim = from.Lerp(towns[next], t);
            float width = Metres * (country.Side == 65 ? 1.55f : 1.8f);
            float high = next == 0 ? Mathf.Exp(Mathf.Lerp(Mathf.Log((country.Side == 65 ? extent * 1.2f : 4.0f) * Metres), Mathf.Log(width), t))
                : width + from.DistanceTo(towns[next]) * .7f * rise * rise;
            var arm = new Vector3(Mathf.Sin(angle) * .58f, .815f, Mathf.Cos(angle) * .58f);
            positions[i] = aim + arm * (high * 2.6f);
            aims[i] = aim;
            heights[i] = high;
        }
        positions = WildlifeLens.Calm(positions, 8);
        aims = WildlifeLens.Calm(aims, 10);
        heights = WildlifeLens.Calm(heights, 10);
    }

    private void Observe(float delta)
    {
        elapsed = encoder == null ? elapsed + delta : frame / (float)filmRate;
        WildlifeView view;
        if (watch != null)
        {
            view = watch.Advance(Math.Min(delta, .1f));
            if (watch.Cut != null) GD.Print($"Observation {elapsed} {watch.Cut}");
        }
        else
        {
            float tick = Math.Min(elapsed * 24, positions.Length - 1);
            int i = (int)tick, j = Math.Min(i + 1, positions.Length - 1);
            view = new(positions[i].Lerp(positions[j], tick - i), aims[i].Lerp(aims[j], tick - i),
                Mathf.Lerp(heights[i], heights[j], tick - i), heights[i]);
            int stop = Math.Min((int)(elapsed / 11), stops.Count - 1);
            caption.Text = stops[stop].Key.ToUpperInvariant();
            caption.Position = new(48, GetViewport().GetVisibleRect().Size.Y - 86);
            caption.Visible = true;
            float t = elapsed - stop * 11;
            caption.Modulate = new Color(1, 1, 1, Mathf.SmoothStep(5, 6, t) * (1 - Mathf.SmoothStep(10, 11, t)));
        }
        float scale = mapScale / Metres;
        var scaled = new WildlifeView(view.Eye * scale, view.Look * scale, view.High * scale, view.Deep * scale);
        lens.Point(camera, scaled);
        float range = scaled.Eye.DistanceTo(scaled.Look);
        camera.Near = Math.Max(.03f * scale, range * (watch == null ? .1f : .004f));
        camera.Far = range + 48 * mapScale;
    }
}
