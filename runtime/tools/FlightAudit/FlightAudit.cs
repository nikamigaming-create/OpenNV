using System.Globalization;
using Godot;
using OpenNV.Runtime.Presentation;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Starts Fallout 3 or New Vegas as usual, has the player moved to one named place and flies with the free camera to others
/// while the game goes on. OPENNV_FLIGHT holds: folder for a few pictures; place to start; places to fly over ...
/// </summary>
public sealed partial class FlightAudit : Node
{
    private readonly RuntimeCoordinator _game = new() { Name = "RuntimeCoordinator", ProcessMode = ProcessModeEnum.Pausable };
    private int _shots;

    public override async void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always;
        try
        {
            var plan = OS.GetEnvironment("OPENNV_FLIGHT").Split(';', StringSplitOptions.TrimEntries); if (plan.Length < 3) throw new ArgumentException("OPENNV_FLIGHT needs a folder, a place to start and a place to fly to.");
            Directory.CreateDirectory(plan[0]); AddChild(_game); var pace = float.TryParse(OS.GetEnvironment("OPENNV_FLIGHT_PACE"), CultureInfo.InvariantCulture, out var asked) ? asked : 20;
            await Until(() => _game.FlightReady, 200, "The game did not begin"); GD.Print("OPENNV_FLIGHT_BEGAN " + _game.FlightState); await Shot(plan[0], "began");
            var places = _game.NamedPlaces(); var stops = plan[1..].Select(name => places.FirstOrDefault(row => row.Name.Equals(name, StringComparison.OrdinalIgnoreCase)) is { Name: not null } found ? found : throw new ArgumentException($"No place is called {name}. There are: {string.Join(", ", places.Select(row => row.Name).Distinct().Order())}")).ToArray();
            if (float.TryParse(OS.GetEnvironment("OPENNV_FLIGHT_HOUR"), CultureInfo.InvariantCulture, out var hour)) _game.SetHour(hour);
            _game.StandAt(stops[0].Marker); await Until(() => _game.UnderOpenSky, 120, "The player was not moved");
            await Until(() => _game.GroundSettled, 60, "The ground did not settle"); var clear = 0; await Until(() => { if (GetTree().Paused) clear = 0; else if (Shown()) clear++; return clear >= 16; }, 180, "The screen stays empty or paused"); GD.Print("OPENNV_FLIGHT_STANDS " + _game.FlightState); await Shot(plan[0], "stands");
            var stood = GetViewport().GetCamera3D().GlobalPosition; if (!_game.Flight.TakeOff()) throw new InvalidOperationException("The camera did not take off: " + _game.FlightState);
            GD.Print($"OPENNV_FILM_FROM {Engine.GetProcessFrames()}");
            var line = new List<Vector2> { new(stood.X, stood.Z) }; foreach (var stop in stops.Skip(1)) line.Add(new(stop.Place.X, stop.Place.Z));
            var total = line.Zip(line.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second)); const float ring = 120; var near = Math.Max(0, total - ring);
            Vector2 On(float along) { for (var leg = 0; leg + 1 < line.Count; leg++) { var span = line[leg].DistanceTo(line[leg + 1]); if (along <= span) return line[leg].Lerp(line[leg + 1], along / span); along -= span; } return line[^1]; }
            Vector2 Smooth(float along) => Enumerable.Range(-6, 13).Select(step => On(Math.Clamp(along + step * 8, 0, total))).Aggregate(Vector2.Zero, (sum, at) => sum + at) / 13;
            var ground = stood.Y; float Ground(Vector2 at) { using var ray = PhysicsRayQueryParameters3D.Create(new(at.X, 900, at.Y), new(at.X, -400, at.Y)); var hit = GetViewport().World3D.DirectSpaceState.IntersectRay(ray); return hit.TryGetValue("position", out var spot) ? spot.AsVector3().Y : float.NaN; }
            float along = 0, high = stood.Y, round = 0; double seconds = 0, shot = 0; Vector3? toward = null; long frames = 0, slow = 0;
            while (round < (OS.HasEnvironment("OPENNV_STREET") ? .55f : 1) * Mathf.Tau)
            {
                await Frames(1);
                // The game stopped for a message: the flight means nothing until it goes on, so it begins again from where the player stands.
                if (GetTree().Paused)
                {
                    while (GetTree().Paused) { Answer(); await Frames(1); }
                    along = round = 0; seconds = shot = 0; frames = slow = 0; toward = null; high = ground = stood.Y; GD.Print($"OPENNV_FILM_FROM {Engine.GetProcessFrames()}"); continue;
                }
                var step = GetProcessDeltaTime(); var delta = (float)Math.Min(.1, step); seconds += delta; frames++; if (step > .05) slow++; Vector2 at; Vector3 look;
                if (along < near) { along += delta * pace * Mathf.SmoothStep(0, 3, (float)seconds + .3f); at = Smooth(along); }
                else { round += delta * .16f; at = line[^1] + (Smooth(near) - line[^1]).Rotated(-round); }
                var heights = Enumerable.Range(0, 6).Select(ahead => Ground(along < near ? Smooth(along + ahead * 12) : at)).Where(float.IsFinite).ToArray(); if (heights.Length != 0) ground = Mathf.Lerp(ground, heights.Max(), 1 - MathF.Exp(-delta * 1.2f));
                var wished = ground + (along < near ? 30 : 38); high = Mathf.Lerp(high, wished, 1 - MathF.Exp(-delta * (wished > high ? 2.4f : .5f))); var ahead2 = Smooth(along + 70);
                look = along < near ? new Vector3(ahead2.X, ground + 4, ahead2.Y).Lerp(new(line[^1].X, ground + 3, line[^1].Y), Mathf.SmoothStep(near - 160, near, along)) : new(line[^1].X, ground + 3, line[^1].Y);
                toward = toward is { } old ? old.Lerp(look, 1 - MathF.Exp(-delta * 2.2f)) : look; _game.Flight.Place(new(at.X, high, at.Y), toward.Value);
                if (seconds >= shot) { shot += 7; await Shot(plan[0], "fly"); GD.Print($"OPENNV_FLIGHT_OVER {seconds:f0}s fps={Engine.GetFramesPerSecond():f0} along={along:f0}/{total:f0} round={round:f1} {_game.FlightState}"); }
            }
            if (OS.HasEnvironment("OPENNV_STREET")) await Street(plan[0]);
            GD.Print($"OPENNV_FILM_TO {Engine.GetProcessFrames()}");
            _game.Flight.Land(); await Until(() => !FreeFlight.Settling || _game.GroundSettled, 60, "The ground was not loaded again"); await Frames(60); await Shot(plan[0], "landed");
            var off = GetViewport().GetCamera3D().GlobalPosition.DistanceTo(stood); GD.Print($"OPENNV_FLIGHT_LANDED off={off:f2} {_game.FlightState}"); if (off > 2) throw new InvalidOperationException($"The player is {off:f1} m from where the camera left them.");
            GD.Print($"OPENNV_FLIGHT_PASS metres={total:f0} frames={frames} slow={slow}"); GetTree().Quit();
        }
        catch (Exception error) { GD.PushError(error.ToString()); GetTree().Quit(1); }
    }

    // Down among the people, at the height of their eyes: from one to the next, over the roofs between.
    private async Task Street(string folder)
    {
        await Until(() => _game.GroundSettled, 30, "The town did not settle"); var camera = GetViewport().GetCamera3D(); var eye = camera.GlobalPosition; var view = eye - camera.GlobalBasis.Z * 30; var met = new List<Vector3>(); var space = GetViewport().World3D.DirectSpaceState;
        bool Clear(Vector3 from, Vector3 to) { using var ray = PhysicsRayQueryParameters3D.Create(from, to); var hit = space.IntersectRay(ray); return !hit.TryGetValue("position", out var spot) || spot.AsVector3().DistanceTo(to) < .9f; }
        async Task Go(Func<float, Vector3> way, double seconds, Func<Vector3> toward)
        { for (var gone = 0.0; gone < seconds;) { await Frames(1); if (GetTree().Paused) { Answer(); continue; } var delta = Math.Min(.1, GetProcessDeltaTime()); gone += delta; eye = way((float)Math.Min(1, gone / seconds)); view = view.Lerp(toward(), 1 - MathF.Exp(-(float)delta * 2.6f)); _game.Flight.Place(eye, view); } }
        var all = _game.SeenPeople(); GD.Print($"OPENNV_FLIGHT_STREET people={all.Count(row => row.Person)} creatures={all.Count(row => !row.Person)}");
        for (var stop = 0; stop < 7; stop++)
        {
            var next = _game.SeenPeople().Where(row => row.Person && met.All(old => old.DistanceTo(row.Feet) > 7)).OrderBy(row => row.Feet.DistanceTo(eye)).Take(12)
                .SelectMany(row => Enumerable.Range(0, 12).Select(turn => (row.Name, Face: row.Feet + Vector3.Up * 1.5f, From: row.Feet + Vector3.Up * 1.8f + new Vector3(MathF.Cos(turn * Mathf.Tau / 12), 0, MathF.Sin(turn * Mathf.Tau / 12)) * 3.4f)))
                .Where(row => Clear(row.From, row.Face) && Clear(row.From + Vector3.Up * 12, row.From)).OrderBy(row => row.From.DistanceTo(eye)).FirstOrDefault();
            if (next.Name is null) { GD.Print("OPENNV_FLIGHT_STREET nobody else can be seen from the street"); break; }
            met.Add(next.Face); var start = eye; var far = start.DistanceTo(next.From); var over = Math.Min(14, far * .25f); Vector3 Face() => _game.SeenPeople().FirstOrDefault(row => row.Name == next.Name) is { Name: not null } still ? still.Feet + Vector3.Up * 1.5f : next.Face;
            await Go(share => { var at = Mathf.SmoothStep(0, 1, share); return start.Lerp(next.From, at) + Vector3.Up * over * MathF.Sin(at * MathF.PI); }, Math.Clamp(far / 11, 2.5, 9), Face); await Go(_ => next.From, 2.5, Face); await Shot(folder, "face");
            GD.Print($"OPENNV_FLIGHT_FACE {next.Name} fps={Engine.GetFramesPerSecond():f0}");
        }
    }

    /// <summary>A message of the game waits for its button, exactly as it would for a player.</summary>
    private void Answer()
    {
        if (GetTree().Root.FindChildren("*", "Control", true, false).OfType<BaseButton>().FirstOrDefault(row => row.IsVisibleInTree() && !row.IsQueuedForDeletion() && row.GetMeta("opennv_source_choice_kind", "").AsString() == "message") is { } answer) answer.EmitSignal(BaseButton.SignalName.Pressed);
    }
    private async Task Frames(int count) { for (var frame = 0; frame < count; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
    private async Task Until(Func<bool> done, double seconds, string what)
    {
        var from = Time.GetTicksMsec(); var said = from; var pressed = from;
        while (!done())
        {
            await Frames(1); var now = Time.GetTicksMsec(); if (now - from > seconds * 1000) { await Shot(OS.GetEnvironment("OPENNV_FLIGHT").Split(';')[0], "stuck"); throw new TimeoutException(what + ": " + _game.FlightState + " says=" + string.Join(" | ", GetTree().Root.FindChildren("*", "Control", true, false).OfType<Control>().Where(row => row.IsVisibleInTree()).Select(row => row switch { BaseButton button => "[" + button.Name + "]", Label label => label.Text, _ => "" }).Where(text => text.Length > 0).Take(30))); }
            Answer();
            if (now - said > 5000) { said = now; GD.Print($"OPENNV_FLIGHT_WAITS {what} {_game.FlightState} open={string.Join(',', GetTree().Root.FindChildren("*", "CanvasLayer", true, false).OfType<CanvasLayer>().Where(row => row.Visible).Select(row => row.Name))}"); }
            if (now - pressed > 1500 && GetTree().Root.FindChildren("*", "CanvasLayer", true, false).OfType<CanvasLayer>().Any(row => row.Visible && row.Name.ToString() == "NativeMovie")) { pressed = now; foreach (var down in new[] { true, false }) GetViewport().PushInput(new InputEventKey { Keycode = Key.Escape, PhysicalKeycode = Key.Escape, Pressed = down }, true); }
        }
    }
    /// <summary>The opening of a game holds the screen black. Nothing worth filming is there until it lets go.</summary>
    private bool Shown()
    {
        if (DisplayServer.GetName() == "headless") return true; if (Engine.GetProcessFrames() % 30 != 0) return false;
        using var picture = GetViewport().GetTexture().GetImage(); var size = picture.GetSize(); float least = 1, most = 0;
        for (var at = 0; at < 200; at++) { var light = picture.GetPixel(at * 37 % size.X, at * 91 % size.Y).Luminance; least = Math.Min(least, light); most = Math.Max(most, light); }
        return most - least > .15f;
    }
    private async Task Shot(string folder, string name)
    {
        if (DisplayServer.GetName() == "headless") return; await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var picture = GetViewport().GetTexture().GetImage(); picture.SaveJpg(Path.Combine(folder, $"{++_shots:00}-{name}.jpg"), .85f);
    }
}
