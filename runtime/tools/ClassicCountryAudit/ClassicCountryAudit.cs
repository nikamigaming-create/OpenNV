using System.Text.Json;
using Godot;
using OpenNV.Runtime.Campaigns.Classic;
using OpenNV.Runtime.Campaigns.Classic.Native;
using OpenNV.Runtime.Campaigns.Fallout1;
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
            Directory.CreateDirectory(temporary);
            Directory.CreateDirectory(args[3]);
            var campaign = args[1];
            var save = Path.Combine(temporary, "campaign.json");
            IFalloutClassicOwnedSource Source() => campaign == "fallout-1" ? Fallout1OwnedContentSource.LoadInstall(args[0]) : Fo2NativeOwnedSource.LoadInstall(args[0]);
            var config = ProjectSettings.GlobalizePath("res://config/");
            JsonElement Rules(string name) => JsonDocument.Parse(File.ReadAllBytes(Path.Combine(config, name))).RootElement;
            using (var source = Source()) using (var catalog = new ClassicMapCatalog(source, campaign))
            {
                var premade = ClassicPremadeReader.Load(campaign, path => catalog.Read(path, out var _))[0];
                var begun = ClassicPlayerSession.Begin(catalog, new(ClassicCharacterDraft.CurrentSchema, campaign, catalog.ProfileId, premade.Id, premade.GcdSha256, premade.BiographySha256, premade.PortraitSha256, premade.Character, null),
                    ClassicRetailRandomContract.Parse(Rules(campaign == "fallout-1" ? "classic-retail-random-fo1-v1.json" : "classic-retail-random-fo2-1.02-v1.json")),
                    combatContracts: campaign == "fallout-1" ? null : new(ClassicSkillContract.Parse(Rules("classic-skill-fo2-1.02-v1.json"))));
                // The second game opens inside a trial; its first way out into the world is past the bridge.
                if (campaign == "fallout-2")
                {
                    var bridge = catalog.Load("maps/arbridge.map").Map;
                    begun.ChangeLevel("maps/arbridge.map", bridge.EnteringElevation, bridge.EnteringTile, bridge.EnteringRotation);
                }
                begun.Save(save);
            }
            var browser = new ClassicWorldBrowser { ShowsFilms = false };
            AddChild(browser);
            browser.Configure(Source(), save, args[2] == "-" ? null : args[2], campaign);
            async Task Frames(int frames)
            {
                for (var frame = 0; frame < frames; frame++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
            async Task Until(Func<bool> done, int frames, string what)
            {
                for (var frame = 0; frame < frames; frame++)
                {
                    if (done()) return;
                    await Frames(1);
                }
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
                using var picture = GetViewport().GetTexture().GetImage();
                picture.SaveJpg(Path.Combine(args[3], $"{++shots:00}-{name}.jpg"), .85f);
            }
            T? Shown<T>() where T : Node => FindChildren("*", "", true, false).OfType<T>().FirstOrDefault(row => !row.IsQueuedForDeletion());
            await Frames(6);
            if (browser.PlayerController is null)
            {
                var resume = FindChild("ClassicContinue", true, false) as Button ?? throw new InvalidOperationException("Continue is absent.");
                if (resume.Disabled) throw new InvalidOperationException("The new campaign cannot be continued.");
                resume.EmitSignal(BaseButton.SignalName.Pressed);
            }
            await Until(() => browser.PlayerController is not null, 600, "The campaign did not open.");
            await Frames(40);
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
                    await Fight(player);
                    var from = player.MapPath;
                    if (player.HitPoints <= 0) throw new InvalidOperationException($"The traveller died in a fight on {from}.");
                    var exits = player.Level.Objects.TopLevelObjects.Where(row => row.Elevation == player.Elevation && (row.Flags & 1) == 0 && Fallout1NativeObjectGraphReader.IsExitGrid(row.Prototype) &&
                        row.InstanceValues is [ClassicMapCatalog.WorldExitIndex or ClassicMapCatalog.TownExitIndex, ..]).Select(row => row.Tile).ToHashSet();
                    var way = exits.Select(tile => ClassicHexGrid.Path(player.Tile, tile, player.Walkable)).Where(path => path.Length != 0).MinBy(path => path.Length) ?? throw new InvalidOperationException($"No way on foot out of {from}.");
                    var asked = 0;
                    while (!player.RequestMove(way[^1]))
                    {
                        if (++asked > 30) throw new InvalidOperationException("The walk out was refused: " + player.Status);
                        await Frames(20);
                        await Fight(player);
                    }
                    for (var frame = 0; frame < 3000 && player.Moving && player.Combat.Active != true && browser.PlayerController?.Afield != true; frame++) await Frames(1);
                    await Frames(5);
                }
                await Until(() => browser.PlayerController?.Afield == true, 60, $"The edge of {player.MapPath} did not lead out: {player.Status}");
            }
            await Shot("start");
            var clock = System.Diagnostics.Stopwatch.StartNew();
            await Out();
            await Frames(20);
            GD.Print($"OPENNV_CLASSIC_COUNTRY_OUT after={clock.ElapsedMilliseconds}ms at={browser.PlayerController!.PlayerPlace}");
            var country = Shown<ClassicCountry>()!;
            var map = country.Map;
            var hex = args[5] == "hex";
            var met = 0;
            await Shot("out");
            if (hex == Shown<ClassicWorldPreview>()!.Camera.FirstPerson)
            {
                Press(Key.V);
                await Frames(8);
                await Shot("other-view");
            }
            var goal = map.Places.First(place => place.Name.Contains(args[4], StringComparison.OrdinalIgnoreCase));
            var began = Player().Doors.CurrentGameTime ?? 0;
            clock.Restart();
            long frames = 0;
            // Along the roads from here to there.
            Vector2[] Way(Vector2 from)
            {
                // Out to every crossing from the goal, then onto the nearest road and along it whichever way is shorter.
                static float Long(IEnumerable<Vector2> road) => road.Zip(road.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second));
                var best = new Dictionary<Vector2, (float Far, Vector2[] Way)> { [goal.At] = (0, [goal.At]) };
                var open = new PriorityQueue<Vector2, float>();
                open.Enqueue(goal.At, 0);
                while (open.TryDequeue(out var here, out var far))
                    foreach (var road in map.Roads.Select(road => road.ToArray()))
                        foreach (var line in new[] { road, [.. road.Reverse()] })
                        {
                            if (line[^1].DistanceTo(here) > 2.5f) continue;
                            var next = far + Long(line);
                            var there = map.Places.FirstOrDefault(place => place.At.DistanceTo(line[0]) < 2.5f)?.At ?? line[0];
                            if (!best.TryGetValue(there, out var known) || next < known.Far)
                            {
                                best[there] = (next, [.. line, .. best[here].Way]);
                                open.Enqueue(there, next);
                            }
                        }
                return map.Roads.Select(road => road.ToArray()).SelectMany(road => new[] { road, [.. road.Reverse()] }).Select(line =>
                {
                    var end = best.Keys.Where(key => key.DistanceTo(line[^1]) < 2.5f).ToArray();
                    if (end.Length == 0) return (Far: float.PositiveInfinity, Way: Array.Empty<Vector2>());
                    var at = Enumerable.Range(0, line.Length).MinBy(index => line[index].DistanceTo(from));
                    return (line[at].DistanceTo(from) * 1.6f + Long(line[at..]) + best[end[0]].Far, [.. line[at..], .. best[end[0]].Way]);
                }).MinBy(row => row.Far).Way is { Length: > 0 } way ? way : throw new InvalidOperationException("No road leads to " + goal.Name);
            }
            // Round the map that was just left, not through it.
            Vector2[] Round(Vector2 from, Vector2[] way)
            {
                if (map.Places.FirstOrDefault(place => !place.Under && place != goal && ClassicCountryMap.Outside(place, from) < 12) is not { } home) return way;
                float across = ClassicCountryMap.HalfAcross + 7, along = ClassicCountryMap.HalfAlong + 7;
                var middle = ClassicCountryMap.Ground(home.At);
                Vector2[] corners = [new(-across, -along), new(across, -along), new(across, along), new(-across, along)];
                var clear = way.SkipWhile(spot => ClassicCountryMap.Outside(home, spot) < 6).ToArray();
                if (clear.Length == 0) return way;
                int Near(Vector2 spot) => Enumerable.Range(0, 4).MinBy(at => (middle + corners[at]).DistanceTo(ClassicCountryMap.Ground(spot)));
                int at = Near(from), to = Near(clear[0]);
                var turns = new List<Vector2> { corners[at] };
                var step = (to - at + 4) % 4 == 3 ? 3 : 1;
                while (at != to)
                {
                    at = (at + step) % 4;
                    turns.Add(corners[at]);
                }
                return [.. turns.Select(corner => country.MapPoint(country.ToGlobal(new Vector3(middle.X + corner.X, 0, middle.Y + corner.Y)))), .. clear];
            }
            var path = Round(country.MapPoint(browser.PlayerController!.PlayerPlace), Way(country.MapPoint(browser.PlayerController!.PlayerPlace)));
            var leg = 0;
            var length = path.Zip(path.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second)) * ClassicCountryMap.Metres;
            var shown = 0;
            var stuck = 0;
            var last = Vector3.Zero;
            var detour = 0;
            var tries = 0;
            var side = 1;
            if (args[5] == "fly")
            {
                var stood = browser.PlayerController!.PlayerPlace;
                var stoodAt = country.MapPoint(stood);
                if (!browser.Flight.TakeOff()) throw new InvalidOperationException("The camera did not take off.");
                GD.Print($"OPENNV_FILM_FROM {Engine.GetProcessFrames()}");
                // Points over the road, high enough to clear the hills on it, then once round the town.
                Vector3 Over(Vector2 at, float high) => country.Scene(at) + Vector3.Up * high;
                var line = Way(country.MapPoint(stood));
                var road = new List<Vector2> { country.MapPoint(stood) };
                foreach (var spot in line) if (spot.DistanceTo(road[^1]) * ClassicCountryMap.Metres > 8) road.Add(spot);
                float along = 0, total = road.Zip(road.Skip(1)).Sum(pair => pair.First.DistanceTo(pair.Second)) * ClassicCountryMap.Metres, high = 6, round = 0;
                var seconds = 0.0;
                var shot = 0.0;
                Vector3? toward = null;
                Vector3 middle = Vector3.Zero;
                Vector2 On(float metres)
                {
                    for (var leg = 0; leg + 1 < road.Count; leg++)
                    {
                        var span = road[leg].DistanceTo(road[leg + 1]) * ClassicCountryMap.Metres;
                        if (metres <= span) return road[leg].Lerp(road[leg + 1], metres / span);
                        metres -= span;
                    }
                    return road[^1];
                }
                Vector2 Smooth(float metres) => Enumerable.Range(-6, 13).Select(step => On(Math.Clamp(metres + step * 7, 0, total))).Aggregate(Vector2.Zero, (sum, at) => sum + at) / 13;
                const float ring = 125;
                var near = total - ring;
                // The same way at a walk, at a drive and in flight, looking for anything that switches instead of blending.
                if (OS.HasEnvironment("OPENNV_POP"))
                    foreach (var (kind, speed, metres, eye) in new[] { ("walk", 5f, 60f, 1.7f), ("drive", 25f, 420f, 1.7f), ("fly", 60f, Math.Max(500, near), 26f) })
                    {
                        var from = kind == "fly" ? 0 : Math.Min(60, total * .1f);
                        var until = Math.Min(metres, Math.Max(20, near - from));
                        browser.Flight.Place(Over(Smooth(from), eye), Over(Smooth(from + 30), eye * .8f));
                        await Frames(150);
                        await new PopWatch(this, args[3], kind, () => "").Follow(gone => (Over(Smooth(from + gone), eye), Over(Smooth(from + gone + 30), eye * .8f)), until, speed, (at, look) => browser.Flight.Place(at, look), () => { });
                    }
                // A look at the town alone starts where the road comes into sight of it.
                if (OS.GetEnvironment("OPENNV_STREET") == "near" && near > 260)
                {
                    along = near - 200;
                    browser.Flight.Place(Over(Smooth(along), 26), Over(Smooth(along + 70), 9));
                    var spot = country.Scene(goal.At);
                    for (var since = Time.GetTicksMsec(); Time.GetTicksMsec() - since < 90000 && !FindChildren("*", "", true, false).OfType<ClassicWorldPreview>().Any(row => row.IsVisibleInTree() && row.ToGlobal(ClassicCountry.Middle) is var heart && new Vector2(heart.X - spot.X, heart.Z - spot.Z).Length() < 60);) await Frames(10);
                    await Frames(120);
                }
                while (round < (OS.HasEnvironment("OPENNV_STREET") ? .55f : 1) * Mathf.Tau)
                {
                    await Frames(1);
                    var delta = (float)Math.Min(.1, GetProcessDeltaTime());
                    seconds += delta;
                    Vector3 at, look;
                    if (along < near)
                    {
                        along += delta * 34 * Mathf.SmoothStep(0, 3, (float)seconds + .3f);
                        var here = Smooth(along);
                        var peak = Enumerable.Range(-2, 8).Max(step => map.HeightAt(Smooth(along + step * 14))) - map.HeightAt(here);
                        high = Mathf.Lerp(high, 20 + Math.Max(0, peak), 1 - MathF.Exp(-delta * 1.1f));
                        at = Over(here, high);
                        look = Over(Smooth(along + 70), 9).Lerp(Over(goal.At, 6), Mathf.SmoothStep(near - 260, near, along));
                    }
                    else
                    {
                        middle = Over(goal.At, 0);
                        var start = Over(Smooth(near), 0) - middle;
                        round += delta * .2f;
                        at = middle + new Vector3(start.X, 0, start.Z).Rotated(Vector3.Up, round) + Vector3.Up * (high = Mathf.Lerp(high, 34, delta * .5f));
                        look = middle + Vector3.Up * 4;
                    }
                    toward = toward is { } old ? old.Lerp(look, 1 - MathF.Exp(-delta * 2.2f)) : look;
                    browser.Flight.Place(at, toward.Value);
                    if (seconds >= shot)
                    {
                        shot += 7;
                        await Shot("fly");
                        GD.Print($"OPENNV_CLASSIC_COUNTRY_FLIGHT {seconds:f0}s fps={Engine.GetFramesPerSecond():f0} along={along:f0}/{total:f0} round={round:f1}");
                    }
                }
                if (OS.HasEnvironment("OPENNV_STREET"))
                {
                    await Street();
                    await Roofs();
                    await Wild();
                }
                GD.Print($"OPENNV_FILM_TO {Engine.GetProcessFrames()}");
                browser.Flight.Land();
                await Frames(20);
                await Shot("landed");
                var off = country.MapPoint(browser.PlayerController!.PlayerPlace).DistanceTo(stoodAt) * ClassicCountryMap.Metres;
                if (off > .5f || browser.PlayerController.Afield != true) throw new InvalidOperationException($"The player was {off:f1} m from where the camera left them.");
                GD.Print("OPENNV_CLASSIC_COUNTRY_PASS");
                browser.QueueFree();
                await Frames(2);
                Directory.Delete(temporary, true);
                GetTree().Quit(0);
                return;
            }
            // Every kind of place from above and from inside. A picture taken again from a hair's breadth away must be the same picture:
            // where whole patches of it change, two surfaces lie in one another and flicker.
            async Task Roofs()
            {
                var here = country.Scene(goal.At);
                var town = FindChildren("*", "", true, false).OfType<ClassicWorldPreview>().Where(row => row.IsVisibleInTree()).MinBy(row => new Vector2(row.ToGlobal(ClassicCountry.Middle).X - here.X, row.ToGlobal(ClassicCountry.Middle).Z - here.Z).Length())!;
                var shells = town.FindChildren("RoofShell", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Select(shell => shell.GlobalTransform * shell.GetAabb()).OrderByDescending(box => box.Size.X * box.Size.Z).ToArray();
                var levels = town.FindChildren("RoofShell", "MeshInstance3D", true, false).Where(shell => shell.HasMeta("roof_level")).Select(shell => shell.GetMeta("roof_level").AsSingle().ToString("f2") + "/" + shell.GetMeta("roof_walls"));
                var people = town.FindChildren("*", "", true, false).Where(node => node.HasMeta("donor_face")).Select(node => (Who: $"{node.GetParent().GetMeta("source_serial", -1)}/{node.GetMeta("source_art")}", Face: node.GetMeta("donor_face").AsString(), Clothes: node.GetMeta("donor_outfit").AsString())).ToArray();
                GD.Print($"OPENNV_CLASSIC_PEOPLE town={town.GetMeta("source_map")} people={people.Length} faces={people.Select(row => row.Face).Distinct().Count()} clothes={people.Select(row => row.Clothes).Distinct().Count()}");
                foreach (var twins in people.GroupBy(row => row.Face).Where(group => group.Count() > 1)) GD.Print($"OPENNV_CLASSIC_TWINS {twins.Key} {string.Join(" ", twins.Select(row => row.Who))}");
                if (people.Length > 0 && (people.Select(row => row.Face).Distinct().Count() < people.Length * .8f || people.GroupBy(row => row.Face).Any(group => group.Count() > 2))) throw new InvalidOperationException("People of one town look like one another.");
                GD.Print($"OPENNV_CLASSIC_ROOFS town={town.GetMeta("source_map")} roofs={shells.Length} hidden={town.FindChildren("RoofShell", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Count(shell => !shell.IsVisibleInTree() || (shell.Layers & ClassicWorldPreview.ModelLayer) == 0)} levels={string.Join(",", levels)}");
                var worst = 0f;
                var count = Math.Min(shells.Length, 7);
                // Close to a wall its picture slides by more than it may when the camera moves a hair: that is no flicker. Stand clear of everything as high as the eye.
                var tall = town.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Where(mesh => mesh.Mesh is not null && mesh.IsVisibleInTree() && mesh.Layers != 0)
                    .Select(mesh => mesh.GlobalTransform * mesh.GetAabb()).Where(row => row.Position.Y < town.GlobalPosition.Y + 1.65f && row.End.Y > town.GlobalPosition.Y + 1.65f && Math.Max(row.Size.X, row.Size.Z) < 12).ToArray();
                Vector3 Clear(Vector3 eye, Aabb room)
                {
                    float Off(Vector3 spot) => tall.Length == 0 ? 0 : tall.Min(row => new Vector2(Math.Max(0, Math.Max(row.Position.X - spot.X, spot.X - row.End.X)), Math.Max(0, Math.Max(row.Position.Z - spot.Z, spot.Z - row.End.Z))).Length());
                    return Enumerable.Range(0, 81).Select(step => eye + new Vector3((step % 9 - 4) * room.Size.X * .1f, 0, (step / 9 - 4) * room.Size.Z * .1f)).OrderByDescending(spot => Math.Min(Off(spot), 1.6f)).ThenBy(spot => spot.DistanceSquaredTo(eye)).First();
                }
                for (var index = 0; index < count; index++)
                {
                    var box = shells[index];
                    var middle = box.GetCenter();
                    var reach = Math.Max(9, Math.Max(box.Size.X, box.Size.Z) * .8f);
                    var turn = index * 1.1f;
                    worst = Math.Max(worst, await Flicker("roof", middle + new Vector3(MathF.Sin(turn) * reach, reach * .55f, MathF.Cos(turn) * reach), middle));
                    if (index < 4)
                    {
                        var floor = Clear(new Vector3(middle.X, town.GlobalPosition.Y + 1.65f, middle.Z), box);
                        worst = Math.Max(worst, await Flicker("inside", floor, floor + new Vector3(MathF.Sin(turn), .18f, MathF.Cos(turn)) * 5));
                    }
                }
                var high = here + Vector3.Up * 60;
                worst = Math.Max(worst, await Flicker("above", high + new Vector3(70, 0, 40), here));
                worst = Math.Max(worst, await Flicker("above", high + new Vector3(-50, 40, -60), here));
                GD.Print($"OPENNV_CLASSIC_FLICKER worst={worst:p2}");
            }
            async Task<float> Flicker(string name, Vector3 at, Vector3 toward)
            {
                browser.Flight.Place(at, toward);
                await Frames(14);
                await Shot(name);
                var speed = Engine.TimeScale;
                Engine.TimeScale = 0;
                browser.Flight.Place(at, toward);
                await Frames(4);
                using var one = await Take();
                var off = (toward - at).Cross(Vector3.Up).Normalized() * Math.Max(.003f, at.DistanceTo(toward) * .0004f);
                browser.Flight.Place(at + off, toward + off);
                await Frames(4);
                using var two = await Take();
                Engine.TimeScale = speed;
                int width = one.GetWidth(), height = one.GetHeight();
                var changed = new bool[width, height];
                var bad = 0;
                byte[] first = one.GetData(), second = two.GetData();
                for (var y = 0; y < height; y++) for (var x = 0; x < width; x++)
                {
                    var index = (y * width + x) * 3;
                    changed[x, y] = Math.Abs(first[index] - second[index]) + Math.Abs(first[index + 1] - second[index + 1]) + Math.Abs(first[index + 2] - second[index + 2]) > 42;
                }
                using var mask = Image.CreateEmpty(width, height, false, Image.Format.L8);
                for (var y = 2; y < height - 2; y++) for (var x = 2; x < width - 2; x++)
                {
                    if (!changed[x, y]) continue;
                    var near = 0;
                    for (var j = -2; j <= 2; j++) for (var i = -2; i <= 2; i++) if (changed[x + i, y + j]) near++;
                    if (near >= 9)
                    {
                        bad++;
                        mask.SetPixel(x, y, Colors.White);
                    }
                }
                var share = bad / (float)(width * height);
                GD.Print($"OPENNV_CLASSIC_FLICKER view={shots:00}-{name} share={share:p2} at={at}");
                if (share > .0008f) mask.SavePng(Path.Combine(args[3], $"{shots:00}-{name}-flicker.png"));
                return share;
                async Task<Image> Take()
                {
                    await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    var picture = GetViewport().GetTexture().GetImage();
                    picture.Convert(Image.Format.Rgb8);
                    return picture;
                }
            }
            // The land between: down in the deepest cuts near the town, before its signs, and where its roads come in.
            async Task Wild()
            {
                var signs = FindChildren("*", "", true, false).OfType<ClassicCountrySigns>().FirstOrDefault();
                var near = ClassicCountryMap.Ground(goal.At);
                foreach (var board in (signs?.GetChildren().OfType<Node3D>() ?? []).OrderBy(row => new Vector2(row.Position.X, row.Position.Z).DistanceTo(near)).Take(3))
                {
                    var front = board.GlobalBasis.Z.Normalized();
                    await Stand("sign", board.GlobalPosition + front * 6.5f + Vector3.Up * 1.9f, board.GlobalPosition + Vector3.Up * 1.7f);
                }
                foreach (var road in map.Roads.Where(row => row[0].DistanceTo(goal.At) < 6 || row[^1].DistanceTo(goal.At) < 6).Take(2))
                {
                    var way = road[0].DistanceTo(goal.At) < 6 ? road : [.. road.Reverse()];
                    var at = Array.FindIndex(way, spot => ClassicCountryMap.Outside(goal, spot) >= 9);
                    if (at < 3) continue;
                    await Stand("road", country.Scene(way[at]) + Vector3.Up * 2.1f, country.Scene(way[at - 3]) + Vector3.Up * .6f);
                    if (way.Length > 4 && ClassicCountryMap.Outside(goal, way[2]) < 1) await Stand("road-end", country.Scene(way[Math.Min(way.Length - 1, 4)]) + Vector3.Up * 3.4f, country.Scene(way[1]));
                }
                var cuts = new List<(Vector2 At, Vector2 Side, float Depth)>();
                for (var y = -130; y <= 130; y += 2)
                    for (var x = -130; x <= 130; x += 2)
                    {
                        var at = goal.At + new Vector2(x, y);
                        if (at.X < 8 || at.Y < 8 || at.X > map.Width - 9 || at.Y > map.Height - 9 || !map.Dry(at) || map.Places.Any(place => ClassicCountryMap.Outside(place, at) < 12) || map.Slope(at) > 3) continue;
                        var low = map.HeightAt(at);
                        var sides = Enumerable.Range(0, 8).Select(turn => Vector2.FromAngle(turn * MathF.PI / 4)).Select(side => (Side: side, Up: map.HeightAt(at + side * 4.5f) - low)).ToArray();
                        var most = sides.MaxBy(side => side.Up);
                        var across = map.HeightAt(at - most.Side * 6) - low;
                        cuts.Add((at, most.Side, most.Up + Math.Clamp(across, 0, 6)));
                    }
                var seen = new List<Vector2>();
                foreach (var cut in cuts.OrderByDescending(row => row.Depth))
                {
                    if (seen.Any(at => at.DistanceTo(cut.At) < 24)) continue;
                    seen.Add(cut.At);
                    GD.Print($"OPENNV_CLASSIC_RAVINE at={cut.At} deep={cut.Depth:f1} m");
                    var along = cut.Side.Orthogonal();
                    var back = country.Scene(cut.At - cut.Side * 7 + along * 5);
                    var foot = country.Scene(cut.At);
                    back.Y = Math.Max(back.Y + 2.5f, foot.Y + 9);
                    await Stand("ravine", back, country.Scene(cut.At + cut.Side * 2.5f - along * 2));
                    if (seen.Count == 4) break;
                }
                async Task Stand(string name, Vector3 at, Vector3 toward)
                {
                    browser.Flight.Place(at, toward);
                    await Frames(30);
                    var waited = 0;
                    while (!country.Growth.Settled && waited++ < 400) await Frames(1);
                    await Frames(20);
                    await Shot(name);
                }
            }
            // Down into the streets, at the height of somebody's eyes and only where somebody could walk, from one crowd to the next.
            async Task Street()
            {
                var here = country.Scene(goal.At);
                var town = FindChildren("*", "", true, false).OfType<ClassicWorldPreview>().Where(row => row.IsVisibleInTree()).MinBy(row => new Vector2(row.ToGlobal(ClassicCountry.Middle).X - here.X, row.ToGlobal(ClassicCountry.Middle).Z - here.Z).Length())!;
                var folk = town.FindChildren("*", "", true, false).OfType<ClassicSourceActorSprite>().Select(row => (Actor: row, Tile: row.GetMeta("source_tile").AsInt32())).Where(row => row.Tile >= 0).ToArray();
                var open = town.Navigation.Walkable;
                GD.Print($"OPENNV_CLASSIC_STREET town={town.GetMeta("source_map")} people={folk.Length} shown={folk.Count(row => row.Actor.IsVisibleInTree())} active={town.ProcessMode}");
                if (folk.Length == 0) return;
                var stops = new List<int>();
                var meets = new Dictionary<int, (ClassicSourceActorSprite Actor, int Tile)>();
                // Where most of them can walk to one another is the street.
                var heart = folk.OrderByDescending(one => folk.Count(other => ClassicHexGrid.Distance(one.Tile, other.Tile) < 14)).Take(12).Select(one => ClassicHexGrid.Neighbors(one.Tile).FirstOrDefault(open.Contains, -1)).Where(tile => tile >= 0)
                    .MaxBy(tile => folk.Count(row => ClassicHexGrid.Neighbors(row.Tile).Any(next => next == tile || open.Contains(next) && ClassicHexGrid.Path(tile, next, open).Length != 0)));
                foreach (var row in folk.OrderByDescending(one => folk.Count(other => ClassicHexGrid.Distance(one.Tile, other.Tile) < 14)))
                {
                    if (stops.Count == 7) break;
                    if (stops.Any(stop => ClassicHexGrid.Distance(stop, row.Tile) < 15)) continue;
                    // Some steps off, where the person can be seen from.
                    var from = Enumerable.Range(0, 6).Select(way =>
                    {
                        var at = row.Tile;
                        var steps = 0;
                        while (steps < 4 && Fo1HexMath.TileInDirection(at, way) is >= 0 and var next && open.Contains(next))
                        {
                            at = next;
                            steps++;
                        }
                        return (at, steps: steps < 3 ? steps : steps + (way == row.Actor.Looks ? 4 : (way + 6 - row.Actor.Looks) % 6 is 1 or 5 ? 2 : 0));
                    }).MaxBy(way => way.steps);
                    if (from.steps < 3 || from.at != heart && ClassicHexGrid.Path(heart, from.at, open).Length == 0) continue;
                    stops.Add(from.at);
                    meets[from.at] = row;
                }
                if (stops.Count == 0) throw new InvalidOperationException("Nobody in the town can be walked up to.");
                Vector3 Eye(Vector3 local) => town.ToGlobal(town.Relief.Foot(local with { Y = 0 })) + Vector3.Up * 1.75f;
                var eye = GetViewport().GetCamera3D().GlobalPosition;
                var view = eye - GetViewport().GetCamera3D().GlobalBasis.Z * 30;
                async Task Go(Func<float, Vector3> way, float metres, float pace, Func<float, Vector3> toward)
                {
                    for (var gone = 0f; gone < metres;)
                    {
                        await Frames(1);
                        var delta = (float)Math.Min(.1, GetProcessDeltaTime());
                        gone += delta * pace;
                        eye = way(Math.Min(1, gone / metres));
                        view = view.Lerp(toward(Math.Min(1, gone / metres)), 1 - MathF.Exp(-delta * 2.4f));
                        browser.Flight.Place(eye, view);
                    }
                }
                (ClassicSourceActorSprite Actor, int Tile) Near(int tile) => meets.TryGetValue(tile, out var meant) && meant.Actor.IsVisibleInTree() ? meant : folk.Where(row => row.Actor.IsVisibleInTree()).DefaultIfEmpty(folk[0]).MinBy(row => ClassicHexGrid.Distance(row.Tile, tile));
                Vector3 Face(int tile) => Near(tile).Actor.GlobalPosition + Vector3.Up * 1.35f;
                var began = eye;
                var down = Eye(Fo1HexMath.Center(stops[0]));
                await Go(share => began.Lerp(down, Mathf.SmoothStep(0, 1, share)), began.DistanceTo(down), 16, _ => Face(stops[0]));
                for (var stop = 0; stop < stops.Count; stop++)
                {
                    if (stop != 0)
                    {
                        var tiles = ClassicHexGrid.Path(stops[stop - 1], stops[stop], open).Prepend(stops[stop - 1]).Select(Fo1HexMath.Center).ToArray();
                        Vector3 On(float at)
                        {
                            at = Math.Clamp(at, 0, tiles.Length - 1);
                            var index = Math.Min(tiles.Length - 2, (int)at);
                            return tiles.Length == 1 ? tiles[0] : tiles[index].Lerp(tiles[index + 1], at - index);
                        }
                        Vector3 Soft(float at) => Enumerable.Range(-3, 7).Select(step => On(at + step * .7f)).Aggregate(Vector3.Zero, (sum, one) => sum + one) / 7;
                        var end = stops[stop];
                        await Go(share => Eye(Soft(share * (tiles.Length - 1))), tiles.Length, 5.5f, share => share > .75f ? Face(end) : Eye(Soft(share * (tiles.Length - 1) + 7)) + Vector3.Down * .25f);
                        if (stop % 2 == 0) await Shot("street");
                    }
                    var stands = eye;
                    await Go(_ => stands, 4.5f, 1.5f, _ => Face(stops[stop]));
                    await Shot("face");
                    GD.Print($"OPENNV_CLASSIC_STREET_FACE tile={stops[stop]} art={Near(stops[stop]).Actor.GetMeta("source_art")} fps={Engine.GetFramesPerSecond():f0}");
                    if (stop == 0 && System.Environment.GetEnvironmentVariable("OPENNV_STREET_COST") == "1") await Cost();
                }
            }
            // What one picture costs here, and how much of it each kind of thing is.
            async Task Cost()
            {
                DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);
                var root = GetTree().Root;
                var sheet = root.GetViewportRid();
                RenderingServer.ViewportSetMeasureRenderTime(sheet, true);
                async Task Take(string name)
                {
                    await Frames(5);
                    double all = 0, cpu = 0, gpu = 0, own = 0;
                    const int count = 14;
                    for (var at = 0; at < count; at++)
                    {
                        var began = System.Diagnostics.Stopwatch.GetTimestamp();
                        await Frames(1);
                        all += System.Diagnostics.Stopwatch.GetElapsedTime(began).TotalMilliseconds;
                        cpu += RenderingServer.ViewportGetMeasuredRenderTimeCpu(sheet) + RenderingServer.GetFrameSetupTimeCpu();
                        gpu += RenderingServer.ViewportGetMeasuredRenderTimeGpu(sheet);
                        own += Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000;
                    }
                    GD.Print($"OPENNV_CLASSIC_STREET_COST {name} frame={all / count:f1}ms cpu={cpu / count:f1} gpu={gpu / count:f1} process={own / count:f1} draws={Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame):f0} triangles={Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame) / 1000:f0}k objects={Performance.GetMonitor(Performance.Monitor.RenderTotalObjectsInFrame):f0} memory={Performance.GetMonitor(Performance.Monitor.RenderVideoMemUsed) / 1e6:f0}MB nodes={Performance.GetMonitor(Performance.Monitor.ObjectNodeCount):f0}");
                }
                IEnumerable<Node> Every(Node from)
                {
                    yield return from;
                    foreach (var child in from.GetChildren()) foreach (var one in Every(child)) yield return one;
                }
                var nodes = Every(root).ToArray();
                await Take("everything");
                GD.Print("OPENNV_CLASSIC_STREET_GROWTH " + country.Growth.Counts);
                string Kind(GeometryInstance3D part)
                {
                    for (Node? up = part; up is not null; up = up.GetParent())
                    {
                        var name = up.Name.ToString();
                        if (up is ClassicWorldPreview) return part.Name;
                        if (up is ClassicSourceActorSprite) return "person";
                        if (up is ClassicCountryGrowth or ClassicCountrySites or ClassicCountryLand or ClassicCountrySigns) return up.GetType().Name;
                        if (up.HasMeta("source_serial") || name.StartsWith("SourceWall_")) return (name.StartsWith("SourceWall_") ? "wall " : "thing ") + up.GetMeta("source_art", "").AsString();
                    }
                    return "?" + part.Name;
                }
                foreach (var group in nodes.OfType<GeometryInstance3D>().Where(part => part.IsVisibleInTree() && (part.Layers & root.GetCamera3D().CullMask) != 0).GroupBy(part => new string([.. Kind(part).TakeWhile(letter => !char.IsDigit(letter))])).OrderByDescending(group => group.Count()).Take(24))
                    GD.Print($"OPENNV_CLASSIC_STREET_PIECES {group.Key} pieces={group.Count()} surfaces={group.Sum(part => part is MeshInstance3D { Mesh: { } mesh } ? mesh.GetSurfaceCount() : 1)} shadows={group.Count(part => part.CastShadow != GeometryInstance3D.ShadowCastingSetting.Off)}");
                async Task Without(string name, Func<Node, bool> which)
                {
                    var hidden = nodes.OfType<Node3D>().Where(node => node.Visible && which(node)).ToArray();
                    foreach (var node in hidden) node.Visible = false;
                    await Take($"without-{name}({hidden.Length})");
                    foreach (var node in hidden) node.Visible = true;
                }
                await Without("growth", node => node is ClassicCountryGrowth);
                await Without("land", node => node is ClassicCountryLand);
                await Without("sites", node => node is ClassicCountrySites);
                await Without("towns", node => node is ClassicWorldPreview);
                await Without("people", node => node is ClassicSourceActorSprite);
                await Without("lamps", node => node is OmniLight3D or SpotLight3D);
                await Without("probes", node => node is ReflectionProbe or VoxelGI or FogVolume or Decal);
                var suns = nodes.OfType<Light3D>().Where(light => light.ShadowEnabled).ToArray();
                foreach (var light in suns) light.ShadowEnabled = false;
                await Take($"without-shadows({suns.Length})");
                foreach (var light in suns) light.ShadowEnabled = true;
                var airs = nodes.OfType<WorldEnvironment>().Select(node => node.Environment).Append(root.GetCamera3D()?.Environment).Where(air => air is not null).Distinct().ToArray();
                var were = airs.Select(air => (air!.SsaoEnabled, air.SsrEnabled, air.GlowEnabled, air.VolumetricFogEnabled, air.SdfgiEnabled, air.SsilEnabled)).ToArray();
                GD.Print($"OPENNV_CLASSIC_STREET_AIR {string.Join(" ", were)}");
                foreach (var air in airs)
                {
                    air!.SsaoEnabled = air.SsrEnabled = air.GlowEnabled = air.VolumetricFogEnabled = air.SdfgiEnabled = air.SsilEnabled = false;
                }
                await Take("without-effects");
                for (var at = 0; at < airs.Length; at++) (airs[at]!.SsaoEnabled, airs[at]!.SsrEnabled, airs[at]!.GlowEnabled, airs[at]!.VolumetricFogEnabled, airs[at]!.SdfgiEnabled, airs[at]!.SsilEnabled) = were[at];
                foreach (var kind in nodes.OfType<Node3D>().Where(node => node.IsProcessing()).GroupBy(node => node.GetType().Name).Where(kind => kind.Key.StartsWith("Classic")).OrderByDescending(kind => kind.Count()).ToArray())
                {
                    foreach (var node in kind) node.SetProcess(false);
                    await Take($"thinking-without-{kind.Key}({kind.Count()})");
                    foreach (var node in kind) node.SetProcess(true);
                }
                foreach (var node in nodes.OfType<Node3D>()) node.SetProcess(false);
                await Take("without-thinking");
                foreach (var node in nodes.OfType<Node3D>()) node.SetProcess(true);
            }
            var first = Player().MapPath;
            Input.ParseInputEvent(new InputEventKey { Keycode = Key.Shift, PhysicalKeycode = Key.Shift, Pressed = true });
            Engine.TimeScale = 4;
            GD.Print($"OPENNV_CLASSIC_COUNTRY_WAY to={goal.Name} road={length:f0}m");
            while (true)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                frames++;
                if (browser.PlayerController is not { } walker) continue;
                if (!walker.Afield)
                {
                    if (country.PlaceAt(Player().WorldPosition)?.Name == goal.Name) break;
                    met++;
                    GD.Print($"OPENNV_CLASSIC_COUNTRY_MET on={Player().MapPath} people={Player().Level.Residents.Count}");
                    Engine.TimeScale = 1;
                    await Frames(40);
                    await Shot("met");
                    await Out();
                    Engine.TimeScale = 4;
                    var here = country.MapPoint(browser.PlayerController!.PlayerPlace);
                    path = Round(here, Way(here));
                    leg = 0;
                    detour = 0;
                    continue;
                }
                if (Shown<ClassicChoiceScreen>() is not null)
                {
                    met++;
                    await Shot("asked");
                    Press(Key.Down);
                    await Frames(2);
                    Press(Key.Enter);
                    await Frames(4);
                    continue;
                }
                var at = country.MapPoint(walker.PlayerPlace);
                while (leg < path.Length - 1 && path[leg].DistanceTo(at) < 3.5f)
                {
                    leg++;
                    tries = 0;
                }
                var toward = ClassicCountryMap.Ground(path[leg]) - ClassicCountryMap.Ground(at);
                var way = new Vector3(toward.X, 0, toward.Y).Normalized();
                if (detour > 0)
                {
                    detour--;
                    way = way.Rotated(Vector3.Up, side * 1.45f);
                }
                walker.WalkRelative(way, 0);
                stuck = walker.PlayerPlace.DistanceTo(last) < .01f ? stuck + 1 : 0;
                last = walker.PlayerPlace;
                // Round whatever stands in the way: a cliff, the wall of a map, a wreck. Further each time, now left, now right.
                if (stuck > 6 && detour == 0 || detour > 0 && stuck > 12)
                {
                    side = detour > 0 || tries % 2 == 1 ? -side : side;
                    tries++;
                    detour = 25 + tries * 12;
                    stuck = 0;
                }
                if (tries > 40)
                {
                    await Shot("stuck");
                    throw new InvalidOperationException($"Stuck at {at} on the way to {goal.Name}, leg {leg}/{path.Length} toward {path[leg]}: slope {map.Slope(at):f2}, {walker.Hindrance(new Vector3(toward.X, 0, toward.Y))}.");
                }
                if (frames % 150 == 0) GD.Print($"  {clock.Elapsed.TotalSeconds:f0}s at={at} leg={leg}/{path.Length} next={path[leg]} fps={Engine.GetFramesPerSecond():f0} ahead={walker.Ahead?.Place.Name} detour={detour} tries={tries} {(tries > 0 ? walker.Hindrance(new Vector3(toward.X, 0, toward.Y)) : "")}");
                var share = leg / (float)path.Length;
                if (share * 8 > shown)
                {
                    shown++;
                    var eyes = Shown<ClassicWorldPreview>()!.Camera;
                    await Shot($"way{shown}");
                    GD.Print($"OPENNV_CLASSIC_COUNTRY_AT {share:p0} at={at} high={map.HeightAt(at):f1} fps={Engine.GetFramesPerSecond():f0} draws={RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame)} nodes={GetTree().GetNodeCount()} cpu={Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000:f0}ms day={((Player().Doors.CurrentGameTime ?? 0) - began) / 864000.0:f1}");
                }
                if (shown == 4)
                {
                    shown++;
                    Press(Key.V);
                    await Frames(6);
                    await Shot("switched");
                    Press(Key.V);
                    await Frames(3);
                }
                if (clock.Elapsed.TotalSeconds > 200)
                {
                    await Shot("late");
                    throw new InvalidOperationException($"Not there after 200 seconds; at {at}, leg {leg}/{path.Length}.");
                }
            }
            Engine.TimeScale = 1;
            await Frames(30);
            await Shot("there");
            Press(Key.V);
            await Frames(10);
            await Shot("there-other");
            var arrived = Player();
            GD.Print($"OPENNV_CLASSIC_COUNTRY_ARRIVED map={arrived.MapPath} tile={arrived.Tile} place={country.PlaceAt(arrived.WorldPosition)?.Name} met={met} seconds={clock.Elapsed.TotalSeconds:f0} frames={frames} days={((arrived.Doors.CurrentGameTime ?? 0) - began) / 864000.0:f1}");
            if (country.PlaceAt(arrived.WorldPosition)?.Name != goal.Name) throw new InvalidOperationException("The walk ended somewhere else.");
            GD.Print("OPENNV_CLASSIC_COUNTRY_PASS");
            GetTree().Quit();
        }
        catch (Exception error)
        {
            GD.PushError(error.ToString());
            GetTree().Quit(1);
        }
        finally
        {
            if (Directory.Exists(temporary)) Directory.Delete(temporary, true);
        }
    }
}
