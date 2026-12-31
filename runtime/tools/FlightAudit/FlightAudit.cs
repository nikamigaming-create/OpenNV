using OpenNV.Runtime.SceneGraph;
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
            var plan = OS.GetEnvironment("OPENNV_FLIGHT").Split(';', StringSplitOptions.TrimEntries);
            if (plan.Length < 3) throw new ArgumentException("OPENNV_FLIGHT needs a folder, a place to start and a place to fly to.");
            Directory.CreateDirectory(plan[0]);
            var goesOn = OS.GetEnvironment("OPENNV_CONTINUE") == "1";
            if (goesOn) _game.PlayContinue();
            AddChild(_game);
            var pace = float.TryParse(OS.GetEnvironment("OPENNV_FLIGHT_PACE"), CultureInfo.InvariantCulture, out var asked) ? asked : 20;
            await Until(() => _game.FlightReady, 200, "The game did not begin");
            // The first cell is published before the opening movie and its queued
            // player placement. Let that placement settle before requesting our move.
            if (!goesOn && OS.HasEnvironment("OPENNV_TRAVERSAL"))
            {
                var ready = 0;
                await Until(() =>
                {
                    ready = _game.FlightReady && !GetTree().Paused ? ready + 1 : 0;
                    return ready >= 120;
                }, 90, "The opening did not release the player");
            }
            GD.Print("OPENNV_FLIGHT_BEGAN " + _game.FlightState);
            await Shot(plan[0], "began");
            if (goesOn && OS.GetEnvironment("OPENNV_QUESTS") is { Length: > 0 } left)
            {
                _game.ClearEyes();
                _going = true;
                await PlayQuests(left);
                return;
            }
            var places = _game.NamedPlaces();
            var stops = plan[1..].Select(name => places.FirstOrDefault(row => row.Name.Equals(name, StringComparison.OrdinalIgnoreCase)) is { Name: not null } found ? found : throw new ArgumentException($"No place is called {name}. There are: {string.Join(", ", places.Select(row => row.Name).Distinct().Order())}")).ToArray();
            if (float.TryParse(OS.GetEnvironment("OPENNV_FLIGHT_HOUR"), CultureInfo.InvariantCulture, out var hour)) _game.SetHour(hour);
            _game.ClearEyes();
            _game.StandAt(stops[0].Marker);
            await Until(() => _game.UnderOpenSky, 120, "The player was not moved");
            await Until(() => _game.GroundSettled, 60, "The ground did not settle");
            var clear = 0;
            await Until(() =>
            {
                if (GetTree().Paused) clear = 0; else if (Shown()) clear++;
                return clear >= 16;
            }, 180, "The screen stays empty or paused");
            GD.Print("OPENNV_FLIGHT_STANDS " + _game.FlightState);
            await Shot(plan[0], "stands");
            if (OS.GetEnvironment("OPENNV_PLACE") is { Length: > 0 } asks)
            {
                _game.PlayUnfelled();
                var ask = _game.PlaceBeside(asks.Split(','));
                await Frames(20);
                await Until(() => ask().All(one => one.Stands), 60, "What was placed does not stand there: " + string.Join("; ", ask().Where(one => !one.Stands).Select(one => one.Name + " " + one.State)));
                await Frames(120);
                foreach (var one in ask()) GD.Print($"OPENNV_FLIGHT_PLACED {one.Name} {one.State}");
                await Shot(plan[0], "placed");
            }
            if (OS.GetEnvironment("OPENNV_ASK") is { Length: > 0 } asking)
            {
                await AnswerAsks(asking);
                return;
            }
            if (OS.GetEnvironment("OPENNV_QUESTS") is { Length: > 0 } quests)
            {
                await PlayQuests(quests);
                return;
            }
            if (OS.GetEnvironment("OPENNV_SAY") is { Length: > 0 } said)
            {
                // Lines of script, keys and uses, one after another, each with a picture.
                foreach (var spoken in said.Split('|', StringSplitOptions.TrimEntries))
                {
                    var parts = spoken.Split(' ', 2);
                    string answer = "";
                    if (parts[0] == "key") foreach (var down in new[] { true, false })
                    {
                        var key = Enum.Parse<Key>(parts[1]);
                        Input.ParseInputEvent(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = down });
                        await Frames(2);
                    }
                    else if (parts[0] == "panel")
                    {
                        // The mouse goes to the key and presses it, as a hand would.
                        if (_game.PanelKey(parts[1]) is not { } spot) answer = "no console";
                        else
                        {
                            var mouse = GetViewport().GetFinalTransform() * spot;
                            Input.ParseInputEvent(new InputEventMouseMotion { Position = mouse, GlobalPosition = mouse });
                            await Frames(14);
                            foreach (var down in new[] { true, false })
                            {
                                Input.ParseInputEvent(new InputEventMouseButton { Position = mouse, GlobalPosition = mouse, ButtonIndex = MouseButton.Left, ButtonMask = down ? MouseButtonMask.Left : 0, Pressed = down });
                                await Frames(8);
                                if (down) await Shot(plan[0], "press");
                            }
                            answer = $"at {mouse.Round()} {_game.PanelState}";
                        }
                    }
                    else if (parts[0] == "use") answer = _game.UseNearest(parts[1]);
                    else if (parts[0] == "face")
                    {
                        var how = parts[1].Split(' ');
                        answer = _game.FaceNearest(float.Parse(how[0], CultureInfo.InvariantCulture), how.Length > 1);
                    }
                    else if (parts[0] == "burst") answer = _game.BurstNearest(byte.Parse(parts[1], CultureInfo.InvariantCulture));
                    else if (parts[0] == "touch") answer = _game.TouchNearest();
                    else if (parts[0] == "hello") answer = _game.Hello();
                    else if (parts[0] == "aim") answer = parts.Length > 1 ? _game.AimAt(int.Parse(parts[1])) : _game.AimState;
                    else if (parts[0] == "radio") answer = _game.Tune(parts.Length > 1 ? parts[1] : null);
                    else if (parts[0] == "sounds") answer = _game.NativeWorldAudio;
                    else if (parts[0] == "room") answer = _game.Room();
                    else if (parts[0] == "near") answer = _game.Near(parts.Length > 1 ? float.Parse(parts[1], CultureInfo.InvariantCulture) : 40);
                    else if (parts[0] == "light") answer = _game.LightState();
                    else if (parts[0] == "talk") answer = _game.Talk;
                    else if (parts[0] == "choose") for (var tries = 0; tries < 40 && (answer = _game.Pick(parts[1])) == "hurried"; tries++) await Frames(30);
                    else if (parts[0] == "deeds") answer = _game.DeedState;
                    else if (parts[0] == "unfelled")
                    {
                        _game.PlayUnfelled();
                        answer = "ok";
                    }
                    else if (parts[0] == "steal") answer = _game.StealNearest();
                    else if (parts[0] == "aid") answer = _game.TakeAid(parts[1]);
                    else if (parts[0] == "action") foreach (var down in new[] { true, false })
                    {
                        Input.ParseInputEvent(new InputEventAction { Action = parts[1], Pressed = down, Strength = down ? 1 : 0 });
                        await Frames(3);
                    }
                    else if (parts[0] == "fire") for (var pull = 0; pull < int.Parse(parts[1], CultureInfo.InvariantCulture); pull++)
                        foreach (var down in new[] { true, false })
                        {
                            Input.ParseInputEvent(new InputEventAction { Action = _game.FireAction, Pressed = down, Strength = down ? 1 : 0 });
                            await Frames(20);
                        }
                    else if (parts[0] == "seconds") for (var until = Time.GetTicksMsec() + (ulong)(1000 * double.Parse(parts[1], CultureInfo.InvariantCulture)); Time.GetTicksMsec() < until;) await Frames(1);
                    else answer = _game.Say(spoken);
                    if (parts[0] is "fire" or "action" or "face") answer += " " + _game.HandState;
                    for (var held = 0; held < 60 && GetTree().Paused; held++)
                    {
                        Answer();
                        await Frames(2);
                    }
                    await Frames(20);
                    GD.Print($"OPENNV_FLIGHT_SAID {spoken} -> {answer} now {_game.MenuState}");
                    await Shot(plan[0], "said");
                }
                GD.Print("OPENNV_FLIGHT_PASS said");
                GetTree().Quit();
                return;
            }
            if (OS.GetEnvironment("OPENNV_EVERYWHERE").Split('/') is { Length: 2 } share)
            {
                // Every place on the map of this land, one after another, as the Pip-Boy travels.
                int mine = int.Parse(share[0], CultureInfo.InvariantCulture), of = int.Parse(share[1], CultureInfo.InvariantCulture), failed = 0;
                var world = stops[0].World;
                var all = places.Where(row => row.World == world).OrderBy(row => row.Marker.ObjectId).ToArray();
                var done = 0;
                for (var index = mine; index < all.Length; index += of)
                {
                    var from = Time.GetTicksMsec();
                    _game.Travel(all[index].Marker);
                    string arrived;
                    try
                    {
                        await Frames(4);
                        await Until(() =>
                        {
                            _game.Refresh();
                            return !_game.Travelling && _game.GroundSettled;
                        }, 120, "The journey did not end");
                        for (var frame = 0; frame < 60; frame++)
                        {
                            _game.Refresh();
                            await Frames(1);
                        }
                        // A marker may hang in the air and a message may stop the world; both end by themselves.
                        for (var since = Time.GetTicksMsec(); (arrived = _game.Arrival(all[index].Marker)).Contains("no ground") && Time.GetTicksMsec() - since < 8000;)
                        {
                            Answer();
                            await Frames(1);
                        }
                    }
                    catch (TimeoutException error) { arrived = "FAILED " + error.Message; }
                    var met = _game.SeenPeople();
                    done++;
                    if (arrived != "ok") failed++;
                    GD.Print($"OPENNV_FLIGHT_VISIT {all[index].Name} {all[index].Marker} {arrived} seconds={(Time.GetTicksMsec() - from) / 1000f:f1} people={met.Count(row => row.Person)} creatures={met.Count(row => !row.Person)}");
                }
                GD.Print($"OPENNV_FLIGHT_{(failed == 0 ? "PASS" : "FAULTS")} everywhere places={done} failed={failed}");
                GetTree().Quit();
                return;
            }
            if (OS.GetEnvironment("OPENNV_ROOMS").Split('/') is { Length: >= 2 } part)
            {
                // Every room behind a door, one after another; a third part names the only ones wanted.
                int mine = int.Parse(part[0], CultureInfo.InvariantCulture), of = int.Parse(part[1], CultureInfo.InvariantCulture), failed = 0, done = 0;
                _game.Say("player.removescriptpackage");
                _game.Say("enableplayercontrols");
                var rooms = _game.Rooms();
                GD.Print($"OPENNV_FLIGHT_ROOMS {rooms.Length}");
                if (part.Length > 2) rooms = [.. rooms.Where(row => part[2].Split(',').Any(name => row.Name.Equals(name, StringComparison.OrdinalIgnoreCase)))];
                for (var index = mine; index < rooms.Length; index += of)
                {
                    var (name, cell, arrival) = rooms[index];
                    var from = Time.GetTicksMsec();
                    string stands;
                    GD.Print($"OPENNV_ROOM_BEGIN {name} {cell}");
                    double loaded = 0;
                    try
                    {
                        await Until(() => _game.FlightReady, 60, "The player is not free");
                        _game.Enter(cell, arrival);
                        await Frames(4);
                        await Until(() => !_game.Travelling, 120, "The room did not open");
                        loaded = (Time.GetTicksMsec() - from) / 1000d;
                        for (var since = Time.GetTicksMsec(); Time.GetTicksMsec() - since < 3000;)
                        {
                            Answer();
                            await Frames(1);
                        }
                        for (var since = Time.GetTicksMsec(); (stands = _game.Entered(cell, arrival)).Contains("no ground") && Time.GetTicksMsec() - since < 5000;)
                        {
                            Answer();
                            await Frames(1);
                        }
                    }
                    catch (Exception error) when (error is TimeoutException or InvalidOperationException) { stands = "FAILED " + error.Message; }
                    var met = _game.SeenPeople();
                    done++;
                    if (stands != "ok") failed++;
                    await Shot(plan[0], name);
                    GD.Print($"OPENNV_ROOM_VISIT {name} {cell} {stands} loaded={loaded:f1}s people={met.Count(row => row.Person)} creatures={met.Count(row => !row.Person)} memory={GC.GetTotalMemory(false) >> 20} {_game.Tune(null)}");
                }
                GD.Print($"OPENNV_FLIGHT_{(failed == 0 ? "PASS" : "FAULTS")} rooms={done} failed={failed}");
                GetTree().Quit();
                return;
            }
            if (int.TryParse(OS.GetEnvironment("OPENNV_ROAD"), out var journeys))
            {
                for (var journey = 0; journey < journeys; journey++)
                {
                    var before = _game.PlacedAround().Length;
                    if (journey % 2 == 0) _game.TravelAndMeet(stops[1 + journey % (stops.Length - 1)].Marker); else _game.Travel(stops[1 + journey % (stops.Length - 1)].Marker);
                    await Frames(5);
                    await Until(() => !_game.Travelling && _game.GroundSettled, 90, "The journey did not end");
                    await Frames(90);
                    var around = _game.PlacedAround();
                    GD.Print($"OPENNV_FLIGHT_ROAD journey={journey} {_game.FlightState} met={string.Join(' ', around.Select(one => $"{one.What}@{one.Away:f0}m"))}");
                    await Shot(plan[0], "road");
                    if (around.Length == 0 && journey % 2 == 0) throw new InvalidOperationException("Nobody was met on the road.");
                }
                GD.Print("OPENNV_FLIGHT_PASS road");
                GetTree().Quit();
                return;
            }
            var stood = GetViewport().GetCamera3D().GlobalPosition;
            if (!_game.Flight.TakeOff()) throw new InvalidOperationException("The camera did not take off: " + _game.FlightState);
            if (OS.HasEnvironment("OPENNV_TRAVERSAL"))
            {
                await MeasureTraversal(stood);
                _game.QuitNativeSession();
                return;
            }
            GD.Print($"OPENNV_FILM_FROM {Engine.GetProcessFrames()}");
            if (double.TryParse(OS.GetEnvironment("OPENNV_WILDLIFE"), CultureInfo.InvariantCulture, out var filmed))
            {
                await FilmWildlife(filmed, [.. stops.Skip(1).Select(stop => stop.Place)]);
                GetTree().Quit();
                return;
            }
            var line = new List<Vector2> { new(stood.X, stood.Z) };
            foreach (var stop in stops.Skip(1)) line.Add(new(stop.Place.X, stop.Place.Z));
            var total = line.Zip(line.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second));
            const float ring = 120;
            var near = Math.Max(0, total - ring);
            Vector2 On(float along)
            {
                for (var leg = 0; leg + 1 < line.Count; leg++)
                {
                    var span = line[leg].DistanceTo(line[leg + 1]);
                    if (along <= span) return line[leg].Lerp(line[leg + 1], along / span);
                    along -= span;
                }
                return line[^1];
            }
            Vector2 Smooth(float along) => Enumerable.Range(-6, 13).Select(step => On(Math.Clamp(along + step * 8, 0, total))).Aggregate(Vector2.Zero, (sum, at) => sum + at) / 13;
            var ground = stood.Y;
            float Ground(Vector2 at)
            {
                using var ray = NativeRays.Between(new(at.X, 900, at.Y), new(at.X, -400, at.Y));
                var hit = GetViewport().World3D.DirectSpaceState.IntersectRay(ray);
                return hit.TryGetValue("position", out var spot) ? spot.AsVector3().Y : float.NaN;
            }
            float along = 0, high = stood.Y, round = 0;
            double seconds = 0, shot = 0;
            Vector3? toward = null;
            long frames = 0, slow = 0;
            using var work = new ThreadWork(GetTree());
            var edge = new RingWatch();
            var picture = new PictureWatch(this);
            var swap = new SwapWatch(this, plan[0]);
            while (round < (OS.HasEnvironment("OPENNV_STREET") ? .55f : 1) * Mathf.Tau)
            {
                await Frames(1);
                work.EndPicture();
                edge.Look();
                // The game stopped for a message: the flight means nothing until it goes on, so it begins again from where the player stands.
                if (GetTree().Paused)
                {
                    while (GetTree().Paused)
                    {
                        Answer();
                        await Frames(1);
                    }
                    along = round = 0;
                    seconds = shot = 0;
                    frames = slow = 0;
                    work.Restart();
                    toward = null;
                    high = ground = stood.Y;
                    GD.Print($"OPENNV_FILM_FROM {Engine.GetProcessFrames()}");
                    continue;
                }
                var step = GetProcessDeltaTime();
                var delta = (float)Math.Min(.1, step);
                seconds += delta;
                frames++;
                if (step > .05) slow++;
                Vector2 at;
                Vector3 look;
                if (along < near)
                {
                    along += delta * pace * Mathf.SmoothStep(0, 3, (float)seconds + .3f);
                    at = Smooth(along);
                }
                else
                {
                    round += delta * .16f;
                    at = line[^1] + (Smooth(near) - line[^1]).Rotated(-round);
                }
                var heights = Enumerable.Range(0, 6).Select(ahead => Ground(along < near ? Smooth(along + ahead * 12) : at)).Where(float.IsFinite).ToArray();
                if (heights.Length != 0) ground = Mathf.Lerp(ground, heights.Max(), 1 - MathF.Exp(-delta * 1.2f));
                var wished = ground + (along < near ? 30 : 38);
                high = Mathf.Lerp(high, wished, 1 - MathF.Exp(-delta * (wished > high ? 2.4f : .5f)));
                var ahead2 = Smooth(along + 70);
                look = along < near ? new Vector3(ahead2.X, ground + 4, ahead2.Y).Lerp(new(line[^1].X, ground + 3, line[^1].Y), Mathf.SmoothStep(near - 160, near, along)) : new(line[^1].X, ground + 3, line[^1].Y);
                toward = toward is { } old ? old.Lerp(look, 1 - MathF.Exp(-delta * 2.2f)) : look;
                _game.Flight.Place(new(at.X, high, at.Y), toward.Value);
                if (seconds >= shot)
                {
                    shot += 7;
                    await Shot(plan[0], "fly");
                    await picture.Look($"{seconds:f0}s");
                    if (frames > 1) await swap.Look(() => _game.Flight.Place(new(at.X, high, at.Y), toward.Value));
                    work.Skip();
                    GD.Print($"OPENNV_FLIGHT_OVER {seconds:f0}s {Cost()} fps={Engine.GetFramesPerSecond():f0} along={along:f0}/{total:f0} round={round:f1} {_game.FlightState}");
                    GD.Print($"OPENNV_FLIGHT_ABSENT {_game.Absent(new(at.X, high, at.Y))}");
                }
            }
            // What the checks after the flight copy and compare is not the game's doing.
            var flown = work.ToString();
            edge.Report("flight");
            GD.Print("OPENNV_FLIGHT_FAR " + _game.FarLand);
            if (OS.HasEnvironment("OPENNV_STREET")) await Street(plan[0]);
            if (OS.HasEnvironment("OPENNV_POP"))
                foreach (var (name, speed, over, length) in new[] { ("walk", 5f, 1.7f, 90f), ("drive", 25f, 2.2f, 420f), ("fly", 60f, 32f, 900f) })
                {
                    // Back along the way it came, at the pace and height of someone on foot, in a car and in the air.
                    var from = Math.Max(0, total - 60);
                    var reach = Math.Min(length, from);
                    var height = float.NaN;
                    if (reach < 20) continue;
                    _game.Flight.Place(new(Smooth(from).X, Ground(Smooth(from)) is var first && float.IsFinite(first) ? first + over : ground + over, Smooth(from).Y), new(Smooth(from - 40).X, ground + over, Smooth(from - 40).Y));
                    await Frames(5);
                    await Until(() => _game.GroundSettled, 60, "The way did not settle");
                    await Frames(90);
                    await new PopWatch(this, plan[0], name, _game.LightState).Follow(gone =>
                    {
                        var at = Smooth(from - gone);
                        var next = Smooth(from - gone - 40);
                        var under = Ground(at);
                        if (float.IsFinite(under)) height = float.IsNaN(height) ? under : Mathf.Lerp(height, under, .12f);
                        return (new(at.X, height + over, at.Y), new(next.X, height + over * .8f, next.Y));
                    }, reach, speed, _game.Flight.Place, Answer);
                    GD.Print("OPENNV_FLIGHT_FAR " + _game.FarLand);
                }
            GD.Print($"OPENNV_FILM_TO {Engine.GetProcessFrames()}");
            var landing = Time.GetTicksMsec();
            _game.Flight.Land();
            await Until(() => !FreeFlight.Settling, 60, "The ground was not loaded again");
            GD.Print($"OPENNV_FLIGHT_SETTLED seconds={(Time.GetTicksMsec() - landing) / 1000f:f2}");
            await Frames(60);
            await Shot(plan[0], "landed");
            await picture.Look("landed");
            var off = GetViewport().GetCamera3D().GlobalPosition.DistanceTo(stood);
            GD.Print($"OPENNV_FLIGHT_LANDED off={off:f2} {_game.FlightState}");
            if (off > 2) throw new InvalidOperationException($"The player is {off:f1} m from where the camera left them.");
            GD.Print($"OPENNV_FLIGHT_OWNERS {Diagnostics.RuntimeFrameWork.Busiest(Engine.GetProcessFrames())}");
            GD.Print($"OPENNV_FLIGHT_{(picture.Holed == 0 ? "PASS" : "HOLES")} metres={total:f0} frames={frames} slow={slow} {flown}");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            if (OS.HasEnvironment("OPENNV_TRAVERSAL") && _game.IsInsideTree()) _game.QuitNativeSession(1);
            else GetTree().Quit(1);
        }
    }

    // Down among the people, at the height of their eyes: from one to the next, over the roofs between.
    private async Task Street(string folder)
    {
        await Until(() => _game.GroundSettled, 30, "The town did not settle");
        var camera = GetViewport().GetCamera3D();
        var eye = camera.GlobalPosition;
        var view = eye - camera.GlobalBasis.Z * 30;
        var met = new List<Vector3>();
        var space = GetViewport().World3D.DirectSpaceState;
        bool Clear(Vector3 from, Vector3 to)
        {
            using var ray = NativeRays.Between(from, to);
            var hit = space.IntersectRay(ray);
            return !hit.TryGetValue("position", out var spot) || spot.AsVector3().DistanceTo(to) < .9f;
        }
        async Task Go(Func<float, Vector3> way, double seconds, Func<Vector3> toward)
        {
            for (var gone = 0.0; gone < seconds;)
            {
                await Frames(1);
                if (GetTree().Paused)
                {
                    Answer();
                    continue;
                }
                var delta = Math.Min(.1, GetProcessDeltaTime());
                gone += delta;
                eye = way((float)Math.Min(1, gone / seconds));
                view = view.Lerp(toward(), 1 - MathF.Exp(-(float)delta * 2.6f));
                _game.Flight.Place(eye, view);
            }
        }
        var all = _game.SeenPeople();
        GD.Print($"OPENNV_FLIGHT_STREET people={all.Count(row => row.Person)} creatures={all.Count(row => !row.Person)}");
        for (var stop = 0; stop < 7; stop++)
        {
            // Close up and lit by a lamp at the eye: a face in the shade tells nothing.
            var close = System.Environment.GetEnvironmentVariable("OPENNV_FACES") == "1";
            var reach = close ? 1.3f : 3.4f;
            var next = _game.SeenPeople().Where(row => row.Person && met.All(old => old.DistanceTo(row.Feet) > 7)).OrderBy(row => row.Feet.DistanceTo(eye)).Take(12)
                .SelectMany(row => Enumerable.Range(0, 12).Select(turn => (row.Name, Face: row.Feet + Vector3.Up * 1.5f, From: row.Feet + Vector3.Up * 1.8f + new Vector3(MathF.Cos(turn * Mathf.Tau / 12), 0, MathF.Sin(turn * Mathf.Tau / 12)) * reach)))
                .Where(row => Clear(row.From, row.Face) && Clear(row.From + Vector3.Up * 12, row.From)).OrderBy(row => row.From.DistanceTo(eye)).FirstOrDefault();
            if (next.Name is null)
            {
                GD.Print("OPENNV_FLIGHT_STREET nobody else can be seen from the street");
                break;
            }
            met.Add(next.Face);
            var start = eye;
            var far = start.DistanceTo(next.From);
            var over = Math.Min(14, far * .25f);
            Vector3 Face() => _game.SeenPeople().FirstOrDefault(row => row.Name == next.Name) is { Name: not null } still ? still.Feet + Vector3.Up * 1.5f : next.Face;
            await Go(share =>
            {
                var at = Mathf.SmoothStep(0, 1, share);
                return start.Lerp(next.From, at) + Vector3.Up * over * MathF.Sin(at * MathF.PI);
            }, Math.Clamp(far / 11, 2.5, 9), Face);
            await Go(_ => next.From, 2.5, Face);
            if (close)
            {
                var eyes = GetViewport().GetCamera3D();
                using var lamp = new OmniLight3D { OmniRange = 6, LightEnergy = 1.2f, Position = new(.5f, .4f, 0) };
                eyes.AddChild(lamp);
                await Frames(3);
                await Shot(folder, "face");
                lamp.QueueFree();
            }
            else await Shot(folder, "face");
            GD.Print($"OPENNV_FLIGHT_FACE {next.Name} fps={Engine.GetFramesPerSecond():f0} {_game.Pieces(next.Name)}");
        }
    }

    /// <summary>A message of the game waits for its button, exactly as it would for a player.</summary>
    /// <summary>Where the time of a frame goes, in milliseconds.</summary>
    private (double, int, int, int, double) _memory;
    private string Cost()
    {
        var seen = GetViewport().GetViewportRid();
        RenderingServer.ViewportSetMeasureRenderTime(seen, true);
        // What tidying memory cost since the last line: how long everything stood still for it, how often, and how much was used up.
        var now = (GC.GetTotalPauseDuration().TotalMilliseconds, GC.CollectionCount(0), GC.CollectionCount(1), GC.CollectionCount(2), GC.GetTotalAllocatedBytes() / 1048576.0);
        var was = _memory;
        _memory = now;
        return $"stood={now.Item1 - was.Item1:f0}ms tidied={now.Item2 - was.Item2}/{now.Item3 - was.Item3}/{now.Item4 - was.Item4} used={now.Item5 - was.Item5:f0}MB kept={GC.GetTotalMemory(false) / 1048576}MB process={Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000:f1} physics={Performance.GetMonitor(Performance.Monitor.TimePhysicsProcess) * 1000:f1} setup={RenderingServer.GetFrameSetupTimeCpu():f1} cpu={RenderingServer.ViewportGetMeasuredRenderTimeCpu(seen):f1} gpu={RenderingServer.ViewportGetMeasuredRenderTimeGpu(seen):f1} draws={Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame):f0} corners={Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame) / 1e6:f1}M objects={Performance.GetMonitor(Performance.Monitor.RenderTotalObjectsInFrame):f0} nodes={Performance.GetMonitor(Performance.Monitor.ObjectNodeCount):f0} bodies={Performance.GetMonitor(Performance.Monitor.Physics3DActiveObjects):f0}";
    }
    private bool _levelling;
    private ulong _answered;
    private int? _choice;
    private bool _chosen;
    private void Answer()
    {
        if (Engine.GetProcessFrames() - _answered < (_levelling ? 3ul : _game.PlayModal ? 12ul : 60ul)) return;
        _answered = Engine.GetProcessFrames();
        // A new level asks for its points and its perk, and nothing else goes on until it has them.
        var level = GetTree().Root.FindChildren("LevelUpMenu", "Control", true, false).OfType<OpenNV.Runtime.Presentation.Ui.NativeOwnedLevelUpMenu>().FirstOrDefault(menu => !menu.IsQueuedForDeletion() && menu.Error is null);
        if (level is null != !_levelling)
        {
            _levelling = level is not null;
            GD.Print($"OPENNV_FLIGHT_LEVEL {(_levelling ? "asks" : "given")}");
        }
        if (level is not null)
        {
            Press(level.NextKey);
            return;
        }
        BaseButton[] rows = [.. GetTree().Root.FindChildren("*", "Control", true, false).OfType<BaseButton>().Where(row => row.IsVisibleInTree() && !row.IsQueuedForDeletion() && row.GetMeta("opennv_source_choice_kind", "").AsString() == "message")];
        if (rows.Length == 0) return;
        // A deed may want one particular answer. The first is given otherwise.
        var wanted = rows.Length > 1 && _choice is { } choice ? rows.FirstOrDefault(row => row.GetMeta("opennv_source_choice_id", -1).AsInt32() == choice) : null;
        if (wanted is not null) _chosen = true;
        (wanted ?? rows[0]).EmitSignal(BaseButton.SignalName.Pressed);
    }
    private async Task Frames(int count)
    {
        for (var frame = 0; frame < count; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
    }
    private async Task Until(Func<bool> done, double seconds, string what)
    {
        var from = Time.GetTicksMsec();
        var said = from;
        var pressed = from;
        while (!done())
        {
            await Frames(1);
            var now = Time.GetTicksMsec();
            if (now - from > seconds * 1000)
            {
                await Shot(OS.GetEnvironment("OPENNV_FLIGHT").Split(';')[0], "stuck");
                throw new TimeoutException(what + ": " + _game.FlightState + " says=" + string.Join(" | ", GetTree().Root.FindChildren("*", "Control", true, false).OfType<Control>().Where(row => row.IsVisibleInTree()).Select(row => row switch { BaseButton button => "[" + button.Name + "]", Label label => label.Text, _ => "" }).Where(text => text.Length > 0).Take(30)));
            }
            Answer();
            if (now - said > 5000)
            {
                said = now;
                GD.Print($"OPENNV_FLIGHT_WAITS {what} {_game.FlightState} open={string.Join(',', GetTree().Root.FindChildren("*", "CanvasLayer", true, false).OfType<CanvasLayer>().Where(row => row.Visible).Select(row => row.Name))}");
            }
            if (now - pressed > 1500 && (pressed = now) > 0 && GetTree().Root.FindChildren("*", "CanvasLayer", true, false).OfType<CanvasLayer>().Any(row => row.Visible && row.Name.ToString() == "NativeMovie"))
            {
                pressed = now;
                foreach (var down in new[] { true, false }) GetViewport().PushInput(new InputEventKey { Keycode = Key.Escape, PhysicalKeycode = Key.Escape, Pressed = down }, true);
            }
        }
    }
    /// <summary>The opening of a game holds the screen black. Nothing worth filming is there until it lets go.</summary>
    private bool Shown()
    {
        if (DisplayServer.GetName() == "headless") return true;
        if (Engine.GetProcessFrames() % 30 != 0) return false;
        using var picture = GetViewport().GetTexture().GetImage();
        var size = picture.GetSize();
        float least = 1, most = 0;
        for (var at = 0; at < 200; at++)
        {
            var light = picture.GetPixel(at * 37 % size.X, at * 91 % size.Y).Luminance;
            least = Math.Min(least, light);
            most = Math.Max(most, light);
        }
        return most - least > .15f;
    }
    private async Task Shot(string folder, string name)
    {
        if (DisplayServer.GetName() == "headless" || OS.HasEnvironment("OPENNV_TRAVERSAL")) return;
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        using var picture = GetViewport().GetTexture().GetImage();
        picture.SaveJpg(Path.Combine(folder, $"{++_shots:00}-{name}.jpg"), .85f);
    }
}
