using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout2.Native;
using OpenNV.Runtime.Content;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Starts a campaign, leaves the first map on foot and walks the land in real time to a town, along the road that leads there.
/// Looks round on the way in both views and checks that the town is entered where it was walked into.
/// Arguments: install, campaign, New Vegas data, folder for a few pictures, town to walk to, "hex", "eyes", "drive", or "fly" to go there with the free camera while the player stays.
/// </summary>
public sealed partial class ClassicCountryAudit : Node
{
    public override async void _Ready()
    {
        var temporary = Path.Combine(Path.GetTempPath(), "opennv-classic-country-" + Guid.NewGuid().ToString("N"));
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length != 6) throw new ArgumentException("Provide install, campaign, New Vegas Data, output folder, town and legs.");
            Directory.CreateDirectory(temporary); Directory.CreateDirectory(args[3]); var campaign = args[1]; var save = Path.Combine(temporary, "campaign.json");
            IFalloutClassicOwnedSource Source() => campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
            var config = ProjectSettings.GlobalizePath("res://config/"); JsonElement Rules(string name) => JsonDocument.Parse(File.ReadAllBytes(Path.Combine(config, name))).RootElement;
            using (var source = Source()) using (var catalog = new ClassicMapCatalog(source, campaign))
            {
                var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out var _))[0];
                var begun = ClassicPlayerSession.Begin(catalog, new(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId, premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null),
                    ClassicRetailRandomContract.Parse(Rules(campaign == "fallout-1" ? "classic-retail-random-fo1-v1.json" : "classic-retail-random-fo2-1.02-v1.json")),
                    combatContracts: campaign == "fallout-1" ? null : new(ClassicSkillContract.Parse(Rules("classic-skill-fo2-1.02-v1.json"))));
                // The second game opens inside a trial; its first way out into the world is past the bridge.
                if (campaign == "fallout-2") { var bridge = catalog.Load("maps/arbridge.map").Map; begun.ChangeLevel("maps/arbridge.map", bridge.EnteringElevation, bridge.EnteringTile, bridge.EnteringRotation); }
                begun.Save(save);
            }
            var browser = new ClassicWorldBrowser(); AddChild(browser);
            browser.Configure(Source(), save, args[2] == "-" ? null : args[2], campaign);
            async Task Frames(int frames) { for (var frame = 0; frame < frames; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            async Task Until(Func<bool> done, int frames, string what)
            {
                for (var frame = 0; frame < frames; frame++) { if (done()) return; await Frames(1); }
                throw new InvalidOperationException(what);
            }
            void Press(Key key)
            {
                foreach (var pressed in new[] { true, false }) GetViewport().PushInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = pressed }, true);
            }
            var shots = 0;
            async Task Shot(string name)
            {
                if (DisplayServer.GetName() == "headless") return;
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                using var picture = GetViewport().GetTexture().GetImage(); picture.SaveJpg(Path.Combine(args[3], $"{++shots:00}-{name}.jpg"), .85f);
            }
            T? Shown<T>() where T : Node => FindChildren("*", "", true, false).OfType<T>().FirstOrDefault(row => !row.IsQueuedForDeletion());
            await Frames(6);
            if (browser.PlayerController is null)
            {
                var resume = FindChild("ClassicContinue", true, false) as Button ?? throw new InvalidOperationException("Continue is absent.");
                if (resume.Disabled) throw new InvalidOperationException("The new campaign cannot be continued.");
                resume.EmitSignal(BaseButton.SignalName.Pressed);
            }
            await Until(() => browser.PlayerController is not null, 600, "The campaign did not open."); await Frames(40);
            ClassicPlayerSession Player() => browser.PlayerController?.Player ?? throw new InvalidOperationException("Nobody is playing.");
            // Whoever attacks on the way is fought off, one swing or shot after another.
            async Task Fight(ClassicPlayerSession player)
            {
                for (var frame = 0; frame < 12000 && player.HitPoints > 0 && (player.Combat.Active == true || player.Combat.Phase != ClassicCombatPhase.Exploration); frame++)
                {
                    if (frame % 12 == 0 && player.Combat.Phase == ClassicCombatPhase.PlayerTurn && player.Combat.PendingStrike is null && !player.Moving)
                    {
                        var points = player.Combat.PlayerActionPoints;
                        var foe = player.Combat.Members.Where(row => row.Handle != ClassicCombatEncounter.PlayerHandle && player.Combat.IsLivingTarget(row.Handle - 1)).Select(row => row.Handle - 1)
                            .OrderBy(serial => ClassicHexGrid.Distance(player.Tile, player.Level.Objects.TopLevelObjects.Single(row => row.Serial == serial).Tile)).FirstOrDefault(-1);
                        if (foe >= 0) try { player.Combat.RequestPlayerAttack(foe); } catch (InvalidOperationException) { }
                        if (player.Combat.Phase == ClassicCombatPhase.PlayerTurn && player.Combat.PendingStrike is null && player.Combat.PlayerActionPoints == points) Press(Key.Space);
                    }
                    await Frames(1);
                }
            }
            // Whatever the first map holds, the way out is walked and then the country begins.
            async Task Out()
            {
                var player = Player();
                for (var step = 0; step < 25 && browser.PlayerController?.Afield != true; step++)
                {
                    await Fight(player); var from = player.MapPath; if (player.HitPoints <= 0) throw new InvalidOperationException($"The traveller died in a fight on {from}.");
                    var exits = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == player.Elevation && (row.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) &&
                        row.InstanceValues is [ClassicMapCatalog.WorldExitIndex or ClassicMapCatalog.TownExitIndex, ..]).Select(row => row.Tile).ToHashSet();
                    var way = exits.Select(tile => ClassicHexGrid.Path(player.Tile, tile, player.Walkable)).Where(path => path.Length != 0).MinBy(path => path.Length) ?? throw new InvalidOperationException($"No way on foot out of {from}.");
                    var asked = 0; while (!player.RequestMove(way[^1])) { if (++asked > 30) throw new InvalidOperationException("The walk out was refused: " + player.Status); await Frames(20); await Fight(player); }
                    for (var frame = 0; frame < 3000 && player.Moving && player.Combat.Active != true && browser.PlayerController?.Afield != true; frame++) await Frames(1);
                    await Frames(5);
                }
                await Until(() => browser.PlayerController?.Afield == true, 60, $"The edge of {player.MapPath} did not lead out: {player.Status}");
            }
            await Shot("start"); var clock = System.Diagnostics.Stopwatch.StartNew(); await Out(); await Frames(20);
            GD.Print($"OPENNV_CLASSIC_COUNTRY_OUT after={clock.ElapsedMilliseconds}ms at={browser.PlayerController!.PlayerPlace}");
            var country = Shown<ClassicCountry>()!; var map = country.Map; var hex = args[5] == "hex"; var met = 0; await Shot("out");
            if (hex == Shown<ClassicWorldPreview>()!.Camera.FirstPerson) { Press(Key.V); await Frames(8); await Shot("other-view"); }
            var goal = map.Places.First(place => place.Name.Contains(args[4], StringComparison.OrdinalIgnoreCase)); var began = Player().Doors.CurrentGameTime ?? 0; clock.Restart(); long frames = 0;
            // Along the roads from here to there.
            Vector2[] Way(Vector2 from)
            {
                // Out to every crossing from the goal, then onto the nearest road and along it whichever way is shorter.
                static float Long(IEnumerable<Vector2> road) => road.Zip(road.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second));
                var best = new Dictionary<Vector2, (float Far, Vector2[] Way)> { [goal.At] = (0, [goal.At]) }; var open = new PriorityQueue<Vector2, float>(); open.Enqueue(goal.At, 0);
                while (open.TryDequeue(out var here, out var far))
                    foreach (var road in map.Roads.Select(road => road.ToArray()))
                        foreach (var line in new[] { road, [.. road.Reverse()] })
                        {
                            if (line[^1].DistanceTo(here) > 2.5f) continue; var next = far + Long(line); var there = map.Places.FirstOrDefault(place => place.At.DistanceTo(line[0]) < 2.5f)?.At ?? line[0];
                            if (!best.TryGetValue(there, out var known) || next < known.Far) { best[there] = (next, [.. line, .. best[here].Way]); open.Enqueue(there, next); }
                        }
                return map.Roads.Select(road => road.ToArray()).SelectMany(road => new[] { road, [.. road.Reverse()] }).Select(line =>
                {
                    var end = best.Keys.Where(key => key.DistanceTo(line[^1]) < 2.5f).ToArray(); if (end.Length == 0) return (Far: float.PositiveInfinity, Way: Array.Empty<Vector2>());
                    var at = Enumerable.Range(0, line.Length).MinBy(index => line[index].DistanceTo(from)); return (line[at].DistanceTo(from) * 1.6f + Long(line[at..]) + best[end[0]].Far, [.. line[at..], .. best[end[0]].Way]);
                }).MinBy(row => row.Far).Way is { Length: > 0 } way ? way : throw new InvalidOperationException("No road leads to " + goal.Name);
            }
            // Round the map that was just left, not through it.
            Vector2[] Round(Vector2 from, Vector2[] way)
            {
                if (map.Places.FirstOrDefault(place => !place.Under && place != goal && ClassicCountryMap.Outside(place, from) < 12) is not { } home) return way;
                float across = ClassicCountryMap.HalfAcross + 7, along = ClassicCountryMap.HalfAlong + 7; var middle = ClassicCountryMap.Ground(home.At); Vector2[] corners = [new(-across, -along), new(across, -along), new(across, along), new(-across, along)];
                var clear = way.SkipWhile(spot => ClassicCountryMap.Outside(home, spot) < 6).ToArray(); if (clear.Length == 0) return way;
                int Near(Vector2 spot) => Enumerable.Range(0, 4).MinBy(at => (middle + corners[at]).DistanceTo(ClassicCountryMap.Ground(spot))); int at = Near(from), to = Near(clear[0]); var turns = new List<Vector2> { corners[at] };
                var step = (to - at + 4) % 4 == 3 ? 3 : 1; while (at != to) { at = (at + step) % 4; turns.Add(corners[at]); }
                return [.. turns.Select(corner => country.MapPoint(country.ToGlobal(new Vector3(middle.X + corner.X, 0, middle.Y + corner.Y)))), .. clear];
            }
            var path = Round(country.MapPoint(browser.PlayerController!.PlayerPlace), Way(country.MapPoint(browser.PlayerController!.PlayerPlace))); var leg = 0; var length = path.Zip(path.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second)) * ClassicCountryMap.Metres; var shown = 0; var stuck = 0; var last = Vector3.Zero; var detour = 0; var tries = 0; var side = 1;
            if (args[5] == "fly")
            {
                var stood = browser.PlayerController!.PlayerPlace; var stoodAt = country.MapPoint(stood); if (!browser.Flight.TakeOff()) throw new InvalidOperationException("The camera did not take off.");
                // Points over the road, high enough to clear the hills on it, then once round the town.
                Vector3 Over(Vector2 at, float high) => country.Scene(at) + Vector3.Up * high; var line = Way(country.MapPoint(stood)); var road = new List<Vector2> { country.MapPoint(stood) };
                foreach (var spot in line) if (spot.DistanceTo(road[^1]) * ClassicCountryMap.Metres > 8) road.Add(spot);
                float along = 0, total = road.Zip(road.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second)) * ClassicCountryMap.Metres, high = 6, round = 0; var seconds = 0.0; var shot = 0.0; Vector3? toward = null; Vector3 middle = Vector3.Zero;
                Vector2 On(float metres) { for (var leg = 0; leg + 1 < road.Count; leg++) { var span = road[leg].DistanceTo(road[leg + 1]) * ClassicCountryMap.Metres; if (metres <= span) return road[leg].Lerp(road[leg + 1], metres / span); metres -= span; } return road[^1]; }
                Vector2 Smooth(float metres) => Enumerable.Range(-6, 13).Select(step => On(Math.Clamp(metres + step * 7, 0, total))).Aggregate(Vector2.Zero, (sum, at) => sum + at) / 13; const float ring = 125; var near = total - ring;
                while (round < Mathf.Tau)
                {
                    await Frames(1); var delta = (float)Math.Min(.1, GetProcessDeltaTime()); seconds += delta; Vector3 at, look;
                    if (along < near)
                    {
                        along += delta * 34 * Mathf.SmoothStep(0, 3, (float)seconds + .3f); var here = Smooth(along); var peak = Enumerable.Range(-2, 8).Max(step => map.HeightAt(Smooth(along + step * 14))) - map.HeightAt(here);
                        high = Mathf.Lerp(high, 20 + Math.Max(0, peak), 1 - MathF.Exp(-delta * 1.1f)); at = Over(here, high); look = Over(Smooth(along + 70), 9).Lerp(Over(goal.At, 6), Mathf.SmoothStep(near - 260, near, along));
                    }
                    else
                    {
                        middle = Over(goal.At, 0); var start = Over(Smooth(near), 0) - middle; round += delta * .2f; at = middle + new Vector3(start.X, 0, start.Z).Rotated(Vector3.Up, round) + Vector3.Up * (high = Mathf.Lerp(high, 34, delta * .5f)); look = middle + Vector3.Up * 4;
                    }
                    toward = toward is { } old ? old.Lerp(look, 1 - MathF.Exp(-delta * 2.2f)) : look; browser.Flight.Place(at, toward.Value);
                    if (seconds >= shot) { shot += 7; await Shot("fly"); GD.Print($"OPENNV_CLASSIC_COUNTRY_FLIGHT {seconds:f0}s fps={Engine.GetFramesPerSecond():f0} along={along:f0}/{total:f0} round={round:f1}"); }
                }
                browser.Flight.Land(); await Frames(20); await Shot("landed"); var off = country.MapPoint(browser.PlayerController!.PlayerPlace).DistanceTo(stoodAt) * ClassicCountryMap.Metres;
                if (off > .5f || browser.PlayerController.Afield != true) throw new InvalidOperationException($"The player was {off:f1} m from where the camera left them.");
                GD.Print("OPENNV_CLASSIC_COUNTRY_PASS"); browser.QueueFree(); await Frames(2); Directory.Delete(temporary, true); GetTree().Quit(0); return;
            }
            var first = Player().MapPath; Input.ParseInputEvent(new InputEventKey { Keycode = Key.Shift, PhysicalKeycode = Key.Shift, Pressed = true }); Engine.TimeScale = 4;
            GD.Print($"OPENNV_CLASSIC_COUNTRY_WAY to={goal.Name} road={length:f0}m");
            while (true)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); frames++; if (browser.PlayerController is not { } walker) continue;
                if (!walker.Afield)
                {
                    if (country.PlaceAt(Player().WorldPosition)?.Name == goal.Name) break;
                    met++; GD.Print($"OPENNV_CLASSIC_COUNTRY_MET on={Player().MapPath} people={Player().Level.Residents.Count}"); Engine.TimeScale = 1; await Frames(40); await Shot("met"); await Out(); Engine.TimeScale = 4;
                    var here = country.MapPoint(browser.PlayerController!.PlayerPlace); path = Round(here, Way(here)); leg = 0; detour = 0; continue;
                }
                if (Shown<ClassicChoiceScreen>() is not null) { met++; await Shot("asked"); Press(Key.Down); await Frames(2); Press(Key.Enter); await Frames(4); continue; }
                var at = country.MapPoint(walker.PlayerPlace); while (leg < path.Length - 1 && path[leg].DistanceTo(at) < 3.5f) { leg++; tries = 0; }
                var toward = ClassicCountryMap.Ground(path[leg]) - ClassicCountryMap.Ground(at); var way = new Vector3(toward.X, 0, toward.Y).Normalized(); if (detour > 0) { detour--; way = way.Rotated(Vector3.Up, side * 1.45f); }
                walker.WalkRelative(way, 0);
                stuck = walker.PlayerPlace.DistanceTo(last) < .01f ? stuck + 1 : 0; last = walker.PlayerPlace;
                // Round whatever stands in the way: a cliff, the wall of a map, a wreck. Further each time, now left, now right.
                if (stuck > 6 && detour == 0 || detour > 0 && stuck > 12) { side = detour > 0 || tries % 2 == 1 ? -side : side; tries++; detour = 25 + tries * 12; stuck = 0; }
                if (tries > 40) { await Shot("stuck"); throw new InvalidOperationException($"Stuck at {at} on the way to {goal.Name}, leg {leg}/{path.Length} toward {path[leg]}: slope {map.Slope(at):f2}, {walker.Hindrance(new Vector3(toward.X, 0, toward.Y))}."); }
                if (frames % 150 == 0) GD.Print($"  {clock.Elapsed.TotalSeconds:f0}s at={at} leg={leg}/{path.Length} next={path[leg]} fps={Engine.GetFramesPerSecond():f0} ahead={walker.Ahead?.Place.Name} detour={detour} tries={tries} {(tries > 0 ? walker.Hindrance(new Vector3(toward.X, 0, toward.Y)) : "")}");
                var share = leg / (float)path.Length; if (share * 8 > shown) { shown++; var eyes = Shown<ClassicWorldPreview>()!.Camera; await Shot($"way{shown}"); GD.Print($"OPENNV_CLASSIC_COUNTRY_AT {share:p0} at={at} high={map.HeightAt(at):f1} fps={Engine.GetFramesPerSecond():f0} draws={RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame)} nodes={GetTree().GetNodeCount()} cpu={Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000:f0}ms things={country.Growth.Drawn} day={((Player().Doors.CurrentGameTime ?? 0) - began) / 864000.0:f1}"); }
                if (shown == 4) { shown++; Press(Key.V); await Frames(6); await Shot("switched"); Press(Key.V); await Frames(3); }
                if (clock.Elapsed.TotalSeconds > 200) { await Shot("late"); throw new InvalidOperationException($"Not there after 200 seconds; at {at}, leg {leg}/{path.Length}."); }
            }
            Engine.TimeScale = 1; await Frames(30); await Shot("there"); Press(Key.V); await Frames(10); await Shot("there-other"); var arrived = Player();
            GD.Print($"OPENNV_CLASSIC_COUNTRY_ARRIVED map={arrived.MapPath} tile={arrived.Tile} place={country.PlaceAt(arrived.WorldPosition)?.Name} met={met} seconds={clock.Elapsed.TotalSeconds:f0} frames={frames} days={((arrived.Doors.CurrentGameTime ?? 0) - began) / 864000.0:f1}");
            if (country.PlaceAt(arrived.WorldPosition)?.Name != goal.Name) throw new InvalidOperationException("The walk ended somewhere else.");
            GD.Print("OPENNV_CLASSIC_COUNTRY_PASS"); GetTree().Quit();
        }
        catch (Exception error) { GD.PushError(error.ToString()); GetTree().Quit(1); }
        finally { if (Directory.Exists(temporary)) Directory.Delete(temporary, true); }
    }
}
