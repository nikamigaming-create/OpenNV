extern alias Native;
using Godot;

using Native::OpenNV.Runtime.Tools;

public partial class Atlas : IWildlifeCountry
{
    private bool observing, tracking;
    private WildlifeWatch? watch;
    private readonly WildlifeLens lens = new();
    private readonly Dictionary<Vector2I, List<WildlifeScreen>> screens = [];
    private readonly Dictionary<Node3D, Vector2> bodySize = [];
    private float elapsed;
    private float approach;
    private int activeStop;

    private Node3D? requestedSubject;
    private bool checkingSight;
    private int frame;
    private int filmFrames, lastViewFrame = -1;
    private float surveyHeading, frameScale = 1, openingSize;
    private int visibleSpeech, lostSpeech;
    private bool review;
    private int filmRate = 24, samplesPerFrame = 1;
    private System.Diagnostics.Process? encoder;

    private void BeginObservation(string[] args)
    {
        checkingSight = args.Contains("--check-sight");
        EndFollow();
        if (roaming) SetRoaming(false);
        observing = true;
        elapsed = 0;
        activeStop = -1;
        visibleSpeech = lostSpeech = 0;
        approach = 0;
        if (args.FirstOrDefault(s => s.StartsWith("--rise=")) is { } rise &&
           (!float.TryParse(rise[7..], System.Globalization.CultureInfo.InvariantCulture, out approach) || !float.IsFinite(approach) || Math.Abs(approach) > 40))
            throw new ArgumentOutOfRangeException(nameof(args), "Initial survey height in cells must be between -40 and 40");
        if (DisplayServer.GetName() != "headless") WildlifeLens.Prepare();
        ReleaseReading();
        var at = focus * Metres;
        requestedSubject = null;
        if (args.FirstOrDefault(s => s.StartsWith("--speaker=")) is { } selection)
        {
            var key = selection[10..];
            requestedSubject = residents.SingleOrDefault(r => r.Key.ToString().Equals(key, StringComparison.OrdinalIgnoreCase)).Value;
            requestedSubject ??= island.Select(w => w.Root).SingleOrDefault(node =>
                sightNames[node].Equals(key, StringComparison.OrdinalIgnoreCase));
            if (requestedSubject == null && uint.TryParse(key, System.Globalization.NumberStyles.HexNumber,
                System.Globalization.CultureInfo.InvariantCulture, out var reference))
                requestedSubject = modern.GetValueOrDefault(reference)?.Root ?? citizens.SingleOrDefault(c => c.Id == reference)?.Root;
            if (requestedSubject == null) throw new InvalidDataException($"No assembled resident {key}");
            at = requestedSubject.GlobalPosition * (Metres / mapScale);
            GD.Print($"Camera requested {key} {sightNames[requestedSubject]}");
        }
        var direction = new Vector3(-.75f, 0, .66f);
        LoadReading(args);
        FrameSpeaker(args);
        float Value(string prefix, float fallback, float low, float high)
        {
            var option = args.SingleOrDefault(s => s.StartsWith(prefix, StringComparison.Ordinal));
            if (option == null) return fallback;
            if (!float.TryParse(option[prefix.Length..], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float value)
                || !float.IsFinite(value) || value < low || value > high)
                throw new ArgumentException($"Invalid {prefix} range {low} to {high}");
            return value;
        }
        surveyHeading = Mathf.DegToRad(Value("--heading=", 0, -360, 360));
        direction = direction.Rotated(Vector3.Up, surveyHeading);
        frameScale = Value("--span=", 1, .1f, 5);
        openingSize = Value("--establish=", 0, .25f, 300);
        if (closeShot && requestedSubject == null) throw new InvalidDataException("A close interview requires a placed speaker.");
        watch = !tabletop && !closeShot && !args.Contains("--survey") && stops.Count == 1 &&
            (residents.Count > 0 || island.Count > 0 || citizens.Count > 0 || modern.Count > 0) ?
            new WildlifeWatch(this, at - direction * 125 + Vector3.Up * 35, [at + direction * 55, at - direction * 55], portrait) : null;
        tracking = args.Contains("--track");
        if (tracking && (watch == null || requestedSubject == null || readings.Count != 0 || approach != 0 || checkingSight))
            throw new InvalidDataException("Tracking needs one visible exterior resident and no reading or approach.");
        bool glide = args.Contains("--glide");
        if (glide && (tabletop || stops.Count != 1 || closeShot || !args.Contains("--survey") || requestedSubject != null))
            throw new InvalidDataException("A glide needs a single survey destination without a subject or tabletop.");
        levels = args.Contains("--levels");
        if (levels && (!args.Contains("--film") || watch != null || !args.Contains("--survey") || glide ||
            tabletop || closeShot || args.Contains("--review") || requestedSubject != null || submitted != null))
            throw new ArgumentException("Level inspection needs a bounded exterior survey film.");
        if (!levels && watch == null && !closeShot) PrepareRoute(glide);
        caption.Visible = false;
        if (status != null) status.Visible = false;
        if (checkingSight)
        {
            testing = true;
            if (watch == null && !closeShot) throw new InvalidDataException("No subject for observation test");
        }
        if (!args.Contains("--film")) return;
        // A bounded export must not take keyboard focus or drop out of
        // observation if the operator uses the desktop during encoding.
        GetWindow().Unfocusable = true;
        float scale = Value("--supersample=", 1, 1, 2);
        if (scale > 1)
        {
            var viewport = GetViewport();
            viewport.Scaling3DScale = scale;
            viewport.TextureMipmapBias = 0;
            GD.Print($"Film samples {viewport.Scaling3DScale:F2} per axis, mip bias {viewport.TextureMipmapBias:F2}");
        }
        filmRate = args.Contains("--60fps") ? 60 : args.Contains("--30fps") ? 30 : 24;
        int length = watch == null && !closeShot ? SurveyLength : 22;
        if (args.FirstOrDefault(s => s.StartsWith("--seconds=")) is { } duration)
        {
            if (!int.TryParse(duration[10..], out length) || length < 1 || length > Math.Max(150, SurveyLength))
                throw new ArgumentException("Film duration outside the selected route");
        }
        review = args.Contains("--review");
        if (review)
        {
            if (watch != null || interior != null) throw new InvalidDataException("Contact sheets require a survey");
            length = stops.Count;
        }
        float samples = Value("--samples=", 1, 1, 4);
        if (samples != MathF.Truncate(samples)) throw new ArgumentException("Film samples must be integral");
        samplesPerFrame = (int)samples;
        if (levels)
        {
            if (filmRate != 24 || samplesPerFrame != 1) throw new ArgumentException("Levels require 24 fps, one sample.");
            length = stops.Count;
        }
        if (filmRate * samplesPerFrame > 120) throw new ArgumentException("Film sample rate exceeds 120 Hz");
        // An offline exposure must span a whole number of simulation ticks.
        // Otherwise the frame synchronizer can quantize a 48 Hz sample to
        // 1/60 s while advancing actors, even with --fixed-fps 48.
        if (samplesPerFrame > 1)
        {
            int rate = filmRate * samplesPerFrame;
            int previous = Engine.PhysicsTicksPerSecond;
            Engine.PhysicsTicksPerSecond = rate * Math.Max(1, (previous + rate - 1) / rate);
            Engine.PhysicsJitterFix = 0;
        }
        filmFrames = checked(length * filmRate * samplesPerFrame);
        var size = GetViewport().GetVisibleRect().Size;
        if (DisplayServer.GetName() == "headless") throw new InvalidOperationException("Film requires a rendering device");
        string filter = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p";
        // Each exposure receives distinct, equally spaced world and lens samples.
        // The pipe has the final timebase. Select only the last sample in each
        // disjoint exposure, then number outputs before timing any subtitles.
        if (samplesPerFrame > 1)
        {
            string weights = samplesPerFrame switch { 2 => "1 1", 3 => "1 2 1", _ => "1 2 2 1" };
            filter = $"tmix=frames={samplesPerFrame}:weights='{weights}',select='eq(mod(n,{samplesPerFrame}),{samplesPerFrame - 1})',setpts=N," + filter;
        }
        if (args.Contains("--slate")) filter += ",ass=observation.ass";
        var output = "observation.mp4";
        if (args.SingleOrDefault(s => s.StartsWith("--export=")) is { } name)
        {
            if (!Guid.TryParseExact(name[9..], "N", out var token)) throw new InvalidDataException("Invalid export token");
            output = $"flight-{token:N}.mp4";
        }
        var start = new System.Diagnostics.ProcessStartInfo("ffmpeg",
            $"-loglevel error -n -f rawvideo -pixel_format rgb24 -video_size {(int)size.X}x{(int)size.Y} -framerate {filmRate} -i pipe:0 -vf \"{filter}\" -c:v libx264 -preset veryfast -crf 16 -maxrate 17M -bufsize 34M -color_primaries bt709 -color_trc bt709 -colorspace bt709 -pix_fmt yuv420p {output}")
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
        if (lastViewFrame != frame || !observing)
        {
            GD.PushError($"Film frame {frame} missing its camera sample (latest {lastViewFrame})");
            GetTree().Quit(1);
            return;
        }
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
        bool seen = CheckInterviewView();
        bool valid = encoder.ExitCode == 0 && frame == filmFrames && completedReadings == readings.Count && seen;
        GD.Print($"Film valid={valid} frames={frame / samplesPerFrame}/{filmFrames / samplesPerFrame} samples={samplesPerFrame} performances={completedReadings}/{readings.Count}");
        if (!valid) GD.PushError("Incomplete picture or facial performance");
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
        float u = (x - a) * n, v = (y - b) * n;
        int col = Math.Min(n - 1, (int)u), row = Math.Min(n - 1, (int)v), k = row * (n + 1) + col;
        float dx = u - col, dy = v - row;
        if (n == 32 && ((col + row) & 1) == 0)
            return (dy >= dx ? tile![k] * (1 - dy) + tile[k + n + 1] * (dy - dx) + tile[k + n + 2] * dx
                : tile![k] * (1 - dx) + tile[k + 1] * (dx - dy) + tile[k + n + 2] * dy) * Metres;
        return (dx + dy <= 1
            ? tile![k] * (1 - dx - dy) + tile[k + 1] * dx + tile[k + n + 1] * dy
            : tile![k + n + 2] * (dx + dy - 1) + tile[k + 1] * (1 - dy) + tile[k + n + 1] * (1 - dx)) * Metres;
    }

    // The survey measures the bed to classify coasts. An eye above a
    // waterfront must instead clear the same surface that WaterSheets draws.
    private float SurfaceFloor(Vector3 point, float fallback)
    {
        float height = Floor(point, fallback);
        if (coast != null) return Math.Max(0, height);
        var key = (Mathf.FloorToInt(point.X / Metres), Mathf.FloorToInt(-point.Z / Metres));
        var owner = country.CellForms.ContainsKey(key) ? country : country.Surroundings ?? country;
        if (owner.WetCells.TryGetValue(key, out var wet) && (wet.Height ?? owner.Water) is { } level)
            return Math.Max(level * Metres, height);
        return height;
    }

    float IWildlifeCountry.Floor(Vector3 point, float fallback)
    {
        if (requestedSubject != null)
        {
            var feet = requestedSubject.GlobalPosition * (Metres / mapScale);
            // A deck or a bridge under the subject can be well above LAND.
            if (Math.Abs(feet.X - point.X) < .25f && Math.Abs(feet.Z - point.Z) < .25f) return feet.Y;
        }
        return SurfaceFloor(point, fallback);
    }
    Vector3 IWildlifeCountry.Sun => new Vector3(-.4f, .74f, .6f).Normalized();
    WildlifeScreen[] IWildlifeCountry.Screens(Vector3 eye) =>
        population != null ? [] : screens.Values.SelectMany(group => group).Where(screen => screen.Middle.DistanceSquaredTo(eye) < 75 * 75).ToArray();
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
            if (SurfaceFloor(p, p.Y - 1) > p.Y) return false;
        }
        if (population == null) return true;
        if (portrait && requestedSubject != null && requestedSubject.GlobalPosition.DistanceTo(at) < 3)
        {
            var from = (eye - requestedSubject.GlobalPosition).Slide(Vector3.Up).Normalized();
            if (from.Dot(-requestedSubject.GlobalBasis.Z.Normalized()) < .54f) return false;
            var face = Head(requestedSubject, bodySize[requestedSubject].X);
            if (!ClearFace(eye, face)) return false;
        }
        using var query = PhysicsRayQueryParameters3D.Create(eye, at.MoveToward(eye, 1.2f), 1);
        return GetWorld3D().DirectSpaceState.IntersectRay(query).Count == 0;
    }
    WildlifeSighting[] IWildlifeCountry.Around(Vector3 eye)
    {
        var sightings = new List<WildlifeSighting>();
        foreach (var body in residents.Values.Cast<Node3D>().Concat(island.Select(i => i.Root)).Concat(citizens.Select(c => c.Root)).Concat(modern.Values.Select(m => m.Root)))
        {
            if (!body.Visible || requestedSubject != null && requestedSubject != body) continue;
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
            sightings.Add(new(body, sightNames.GetValueOrDefault(body, "resident"), point, size.X, size.Y, true, null, false));
        }
        return sightings.ToArray();
    }

    private void Observe(float delta)
    {
        if (encoder != null && samplesPerFrame > 1 && frame > 0 && Math.Abs(delta * filmRate * samplesPerFrame - 1) > .01f)
        {
            GD.PushError($"Film sample interval {delta} differs from 1/{filmRate * samplesPerFrame}. Check --fixed-fps.");
            GetTree().Quit(1);
            return;
        }
        if (encoder != null) lastViewFrame = frame;
        if (levels)
        {
            try { LevelView(); }
            catch (Exception ex)
            {
                ready = false;
                GD.PushError(ex.ToString());
                GetTree().Quit(1);
            }
            return;
        }
        elapsed = ShotTime(delta);
        if (review) elapsed += MathF.Floor(elapsed) * 12 + (tabletop ? 13.5f : 9.5f);
        WildlifeView view;
        UpdateReading();
        if (closeShot) view = CloseView();
        else if (tracking)
        {
            // A fixed world bearing lets feet be inspected against the ground
            // through a full stride. No camera easing or changes to the actor.
            var actor = requestedSubject!;
            if (!actor.IsVisibleInTree()) throw new InvalidDataException("Tracked resident left the active scene.");
            var aim = actor.GlobalPosition * (Metres / mapScale) + Vector3.Up;
            var arm = new Vector3(0, .65f, 5.8f).Rotated(Vector3.Up, surveyHeading);
            view = new(aim + arm, aim, 3.1f * frameScale, 1.5f);
        }
        else if (watch != null)
        {
            watch.HoldInterview = readings.Count > 0 && elapsed + chapterOffset < InterviewEnd + 1.25;
            view = Portrait(watch.Advance(Math.Min(delta, .1f)));
            // Give a close watch its wider geographic context. The moving lens meets
            // the unmodified patrol before it chooses and dives to the subject.
            if (approach != 0 && elapsed < 6.3f)
            {
                var ratio = 1 - Mathf.SmoothStep(0, 6.3f, elapsed);
                var above = focus * Metres;
                var aim = view.Look.Lerp(above, ratio);
                var height = Mathf.Exp(Mathf.Lerp(MathF.Log(view.High), MathF.Log(MathF.Abs(approach) * Metres), ratio));
                var arm = (view.Eye - view.Look) / view.High;
                var overhead = arm.Slide(Vector3.Up).Normalized() * .61f + Vector3.Up * 1.4f;
                var eye = aim + arm.Lerp(overhead, ratio).Rotated(Vector3.Up, Math.Sign(approach) * .82f * ratio) * height;
                view = new(eye, aim, height, Mathf.Lerp(view.Deep, height * .8f, ratio));
            }
            if (watch.Cut != null) GD.Print($"Observation {elapsed} {watch.Cut}");
        }
        else
        {
            float tick = Math.Min(elapsed * 24, positions.Length - 1);
            int i = (int)tick, j = Math.Min(i + 1, positions.Length - 1);
            view = new(positions[i].Lerp(positions[j], tick - i), aims[i].Lerp(aims[j], tick - i),
                Mathf.Lerp(heights[i], heights[j], tick - i), heights[i]);
            float progress = elapsed - (tabletop ? 4 : 0);
            int stop = Math.Clamp((int)(progress / 13), 0, stops.Count - 1);
            // Page only the two endpoints of a leg. Both are resident before
            // the camera leaves a town, and remain so throughout the descent.
            if (current != null && activeStop != stop)
            {
                var aim = stops[stop].Value;
                var previous = stops[Math.Max(0, stop - 1)].Value;
                var point = new Vector2(aim.X, aim.Y);
                if (stop > 0 || point.DistanceSquaredTo(loadedCenter) > .01f)
                    Page(point, stop > 0 ? new Vector2(previous.X, previous.Y) : null);
                activeStop = stop;
            }
            caption.Text = stops[stop].Key.ToUpperInvariant();
            caption.Position = new(48, GetViewport().GetVisibleRect().Size.Y - 86);
            caption.Visible = encoder == null;
            float t = progress - stop * 13;
            caption.Modulate = new Color(1, 1, 1, Mathf.SmoothStep(6, 7, t) * (1 - Mathf.SmoothStep(12, 13, t)));
        }
        float scale = mapScale / Metres;
        var scaled = new WildlifeView(view.Eye * scale, view.Look * scale, view.High * scale, view.Deep * scale);
        if (interior == null) CenterTerrain(new(scaled.Look.X / mapScale, -scaled.Look.Z / mapScale));
        lens.Point(camera, scaled, scale);
        float range = scaled.Eye.DistanceTo(scaled.Look);
        camera.Near = Math.Max(.03f * scale, range * (watch == null && !closeShot ? .1f : .004f));
        camera.Far = range + Math.Max(48 * mapScale, scaled.High * 1.5f);
        if (atlasSun != null && interior == null)
        {
            // A constant near cascade during the approach avoids rescaling
            // the shadow atlas for each footstep or slight camera movement.
            if (tracking || closeShot) atlasSun.DirectionalShadowMaxDistance = 110 * scale;
            else if (watch == null) atlasSun.DirectionalShadowMaxDistance = Math.Max(10 * mapScale, range + scaled.High * 1.1f);
        }
        if (speaking && requestedSubject != null && (encoder != null || checkingSight))
        {
            var actor = requestedSubject;
            bool found = (closeShot ? indoorEye.HasValue : watch?.Watching(actor) == true) &&
                actor.IsVisibleInTree() && FaceInView(actor);
            if (found) visibleSpeech++;
            else if (lostSpeech++ == 0) GD.Print($"Lost sight of speaker at {elapsed:F3}s");
        }
    }

    private bool CheckInterviewView()
    {
        if (readings.Count == 0) return true;
        GD.Print($"Interview sight visible={visibleSpeech} lost={lostSpeech}");
        return visibleSpeech > 0 && lostSpeech == 0;
    }
}
