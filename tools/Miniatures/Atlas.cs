using Godot;

public partial class Atlas : Node3D
{
    public override void _Ready()
    {
        try
        {
            var args = OS.GetCmdlineUserArgs();
            if (args.Length < 2) throw new ArgumentException("Provide a master and place name, or audit and master paths.");
            if (args[0] == "audit")
            {
                PaintAudit.Fixtures();
                ScriptInventory.Fixture();
                Scenery.TestControllerBlocks();
                HavokClip.Fixture();
                ModernCast.Fixture();
                ToeTravel.Fixture(this);
                WalkSurface.Fixture();
                float[] square = [0, 1, 2, 3];
                if (WorldGrid.Difference(square, [1, 9, 3, 9], 2, true) != 0 ||
                    WorldGrid.Difference(square, [2, 5, 9, 9], 2, false) != 2)
                    throw new InvalidDataException("Terrain seam orientation");
                byte[] sample = [0, 0, 128, 63, 2, 255, 253, 4, 0, 0, 0];
                if (!Landscape.Decode(sample, 2).SequenceEqual(new float[] { 3f / 16, 2f / 16, 0, 4f / 16 }))
                    throw new InvalidDataException("Delta test");
                foreach (var path in args.Skip(1).Where(a => a != "--inventory"))
                {
                    GD.Print(path);
                    if (Path.GetFileName(path).Equals("Fallout4.esm", StringComparison.OrdinalIgnoreCase)) PaintAudit.Owned(path, args.Contains("--inventory"));
                    var maps = Landscape.Read(path);
                    if (maps.Count == 0) throw new InvalidDataException("No landscapes");
                    if (Path.GetFileName(path).Equals("FalloutNV.esm", StringComparison.OrdinalIgnoreCase))
                    {
                        var refs = maps[0].References;
                        GD.Print($"New Vegas initial flags only: disabled={refs.Count(p => (p.Flags & 0x800) != 0)}, enabled distant candidates={refs.Count(p => (p.Flags & 0x8800) == 0x8000)}");
                    }
                    foreach (var m in maps.Take(3))
                        GD.Print($"{m.Name} {m.Tiles.Count} missing {m.Missing} places {m.Places.Count} placements {m.References.Count + m.Objects.Count} without transform {m.MissingTransforms}");
                }
                GetTree().Quit();
                return;
            }
            Start(args);
        }
        catch (Exception e)
        {
            ready = false;
            GD.PushError(e.ToString());
            GetTree().Quit(1);
        }
    }
    private int? detailRadius;
    private float? observationHour;
    private void Start(string[] args)
    {
        if (nextPlace != null && !args.Contains("--interior"))
        {
            // A menu jump replaces the old shot and its subject. Keep the same
            // installation, plugin order, language and world catalogue.
            string[] oneShot = ["--speaker=", "--reading=", "--offset=", "--stop=", "--rise=", "--heading=", "--angle=", "--portrait", "--close", "--tour"];
            args = args.Where(value => value != "--track" && !oneShot.Any(prefix => value.StartsWith(prefix, StringComparison.Ordinal))).ToArray();
        }
        submitted = args.Any(s => s.StartsWith("--rays=")) ? [] : null;
        if (args.SingleOrDefault(a => a.StartsWith("--detail=")) is { } radius)
        {
            if (!int.TryParse(radius[9..], out int cellsWide) || cellsWide is < 1 or > 12)
                throw new ArgumentException("Detail radius must be between one and twelve cells");
            detailRadius = cellsWide;
        }
        observationHour = null;
        if (args.SingleOrDefault(a => a.StartsWith("--hour=")) is { } chosen)
        {
            float hour = float.Parse(chosen[7..], System.Globalization.CultureInfo.InvariantCulture);
            if (!float.IsFinite(hour) || hour < 0 || hour >= 24) throw new ArgumentOutOfRangeException(nameof(args));
            observationHour = hour;
        }
        LoadInstallation(args[0], args);
        if (args.Contains("--motion-audit"))
        {
            HavokClip.Fixture();
            ModernMotion.Audit(args[0]);
            GetTree().Quit();
            return;
        }
        string? plugin = args.SingleOrDefault(arg => arg.StartsWith("--plugin="))?[9..];
        if (records != null && (args.Contains("--cast") || args.Contains("--audition")) && plugin != null)
        {
            var info = args.Where(arg => arg.StartsWith("--info=")).SelectMany(arg => arg[7..].Split(',')).Select(id => Convert.ToUInt32(id, 16)).ToHashSet();
            Casting.Audit(records, Path.GetFileName(plugin), args.Contains("--audition"), info);
            GetTree().Quit();
            return;
        }
        if (records != null && args.FirstOrDefault(a => a.StartsWith("--morph=")) is { } probe)
        {
            Casting.Morph(probe[8..]);
            GetTree().Quit();
            return;
        }
        if (plugin != null && records == null) throw new NotSupportedException("Only the native Fallout stack supports plugins");
        if (args.Contains("--scripts"))
        {
            new ScriptInventory().Audit(args[0], records, args.Contains("--only-plugin") ? Path.GetFileName(plugin) : null, args.Contains("--expansions"));
            GetTree().Quit();
            return;
        }
        if (args.Contains("--interior"))
        {
            OpenInterior(args);
            return;
        }
        var maps = catalog ??= Landscape.Read(args[0], records, args.Contains("--only-plugin") ? Path.GetFileName(plugin) : null, args.Contains("--expansions"));
        if (maps.Count == 0) throw new InvalidDataException("No exterior landscapes in this selection");
        if (args.Contains("--grid"))
        {
            foreach (var map in maps) WorldGrid.Write(map);
            GetTree().Quit();
            return;
        }
        if (args.Contains("--list"))
        {
            foreach (var map in maps)
            {
                GD.Print("Map " + System.Text.Json.JsonSerializer.Serialize(new { world = map.Name, count = map.Places.Count, cells = map.Tiles.Count, missing = map.Missing }));
                foreach (var (region, effects) in map.Island.RegionalSounds)
                    foreach (var (id, weight) in effects)
                    {
                        var effect = map.Island.Effects.GetValueOrDefault(id);
                        GD.Print("Sound " + System.Text.Json.JsonSerializer.Serialize(new { region, id, weight, file = effect.File, volume = effect.Volume }));
                    }
                foreach (var (key, p) in map.Places.OrderBy(p => p.Key, StringComparer.OrdinalIgnoreCase))
                {
                    var cell = (Mathf.FloorToInt(p.X), Mathf.FloorToInt(p.Y));
                    GD.Print("Place " + System.Text.Json.JsonSerializer.Serialize(new
                    {
                        world = map.Name,
                        place = key,
                        region = map.Regions.GetValueOrDefault(key),
                        x = p.X,
                        y = p.Y,
                        land = map.Tiles.ContainsKey(cell) || map.Surroundings?.Tiles.ContainsKey(cell) == true
                    }));
                }
            }
            GetTree().Quit();
            return;
        }
        if (nextPlace != null) args[1] = nextPlace;
        var world = nextWorld >= 0 ? maps[nextWorld] : args.Length > 2 && !args[2].StartsWith("--") ? maps.Single(m => m.Name.Equals(args[2], StringComparison.OrdinalIgnoreCase)) :
            maps.FirstOrDefault(m => m.Name.Equals(args[1], StringComparison.OrdinalIgnoreCase)) ?? maps.FirstOrDefault(m => m.Places.ContainsKey(args[1])) ?? maps[0];
        var matches = world.Places.Where(p => p.Key.Contains(args[1], StringComparison.OrdinalIgnoreCase)).OrderBy(p => p.Key.Length).ToList();
        if (args[1] == "*" || matches.Count == 0)
        {
            GD.Print(string.Join(", ", world.Places.Keys.Order()));
            GetTree().Quit(args[1] == "*" ? 0 : 1);
            return;
        }
        var place = matches.First();
        country = world;
        tabletop = world.Side == 65 && args.Contains("--tabletop");
        stops.Add(place);
        foreach (string name in args.Where(s => s.StartsWith("--stop=")).Select(s => s[7..]))
        {
            // Godot trims trailing command-line whitespace. Keep the original
            // spelling from the winning record and reject ambiguous matches.
            var stop = world.Places.FirstOrDefault(p => p.Key.Equals(name, StringComparison.OrdinalIgnoreCase));
            if (stop.Key == null)
            {
                var candidates = world.Places.Where(p => p.Key.Trim().Equals(name.Trim(), StringComparison.OrdinalIgnoreCase)).ToList();
                if (candidates.Count != 1) throw new InvalidDataException($"Expected one stop named '{name}' in {world.Name}, found {candidates.Count}");
                stop = candidates[0];
            }
            stops.Add(stop);
        }
        if (args.Contains("--tour"))
        {
            var remaining = world.Places.Where(p => !stops.Contains(p)).ToList();
            while (remaining.Count > 0)
            {
                var last = stops[^1].Value;
                var next = remaining.MinBy(p => Math.Pow(p.Value.X - last.X, 2) + Math.Pow(p.Value.Y - last.Y, 2));
                stops.Add(next);
                remaining.Remove(next);
            }
        }
        GD.Print($"World placements {world.Objects.Count + world.References.Count}, missing transforms {world.MissingTransforms}");
        GD.Print($"{world.Name} {place} tiles={world.Tiles.Count} missing={world.Missing}");
        if (world.Side != 65)
        {
            if (world.Cyrodiil != null)
            {
                routine = new OblivionSchedule(world);
                if (observationHour is { } hour) routine.Advance((hour - routine.Hour + 24) % 24);
                GD.Print($"Schedule initial state hour={routine.Hour:F2} new-game quest stages, no executed quest scripts");
            }
            DrawTown(args[0], world, place.Value);
        }
        if (world.Side == 65)
        {
            using var art = new MorrowindArt(world.Masters);
            LoadIsland(world, art, place.Value);
            int shown = 0, failed = 0, distant = 0, distantFailed = 0;
            var axis = new Basis(Vector3.Right, -Mathf.Pi / 2).Scaled(Vector3.One / 8192);
            int radiusCells = detailRadius ?? 2;
            bool Near(float[] p) => stops.Any(stop => Math.Abs(p[0] / 8192 - stop.Value.X) < radiusCells && Math.Abs(p[1] / 8192 - stop.Value.Y) < radiusCells);
            var nearby = world.Objects.Where(o => Near(o.Pose)).ToList();
            foreach (var kind in nearby.GroupBy(o => world.Kinds.GetValueOrDefault(o.Id, "unknown")))
                GD.Print($"{kind.Key} {kind.Count()} models={kind.Count(o => world.Models.ContainsKey(o.Id))}");
            var selected = world.Objects.Where(o => world.Models.ContainsKey(o.Id) && !Path.GetFileName(world.Models[o.Id]).StartsWith("marker_", StringComparison.OrdinalIgnoreCase) &&
                (Near(o.Pose) || world.Kinds.GetValueOrDefault(o.Id) == "STAT"));
            foreach (var group in selected.GroupBy(o => world.Models[o.Id], StringComparer.OrdinalIgnoreCase))
            {
                ArrayMesh mesh;
                try { mesh = art.Load(group.Key); mesh.ResourceName = group.Key; }
                catch (Exception ex) when (ex is IOException or InvalidDataException or KeyNotFoundException or IndexOutOfRangeException)
                {
                    failed += group.Count(o => Near(o.Pose));
                    distantFailed += group.Count(o => !Near(o.Pose));
                    GD.Print($"Unsupported {group.Key} {ex.Message}");
                    continue;
                }
                var instances = group.Where(o => Near(o.Pose) || mesh.GetAabb().Size.Length() * o.Scale >= 512).ToList();
                if (instances.Count == 0) continue;
                // Cull whole four-cell groups. A single island-wide batch per rock or
                // house would submit every distant copy even in a close portrait.
                foreach (var section in instances.GroupBy(o => (Mathf.FloorToInt(o.Pose[0] / 32768), Mathf.FloorToInt(o.Pose[1] / 32768))))
                {
                    var batch = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = section.Count() };
                    int i = 0;
                    foreach (var o in section)
                    {
                        var p = o.Pose;
                        var rotation = Basis.FromEuler(new(-p[3], -p[4], -p[5]), EulerOrder.Zyx);
                        var transform = new Transform3D(axis * rotation.Scaled(Vector3.One * o.Scale), axis * new Vector3(p[0], p[1], p[2]));
                        DrawInstance(batch, i++, transform, o.Id);
                        if (Near(p))
                        {
                            RegisterScreen(mesh, transform);
                            if (world.Kinds.GetValueOrDefault(o.Id) == "STAT")
                            {
                                NoteExtent(transform * mesh.GetAabb(), group.Key);
                                streets.Register(mesh, new(rotation.Scaled(Vector3.One * o.Scale), new(p[0], p[1], p[2])));
                            }
                        }
                    }
                    AddChild(new MultiMeshInstance3D { Multimesh = batch });
                }
                shown += instances.Count(o => Near(o.Pose));
                distant += instances.Count(o => !Near(o.Pose));
            }
            GD.Print($"Distant statics {distant}, unsupported distant {distantFailed}");
            movingSurfaces.AddRange(art.Surfaces);
            GD.Print($"UV controllers {movingSurfaces.Count}");
            PaintGround(world, art, place.Value);
            foreach (var person in island) person.Settle();
            GD.Print($"Instanced {shown}, unsupported models {failed}, without model {nearby.Count() - shown - failed}, missing textures {art.MissingTextures}");
        }
        MakeMenu();
        Build(world, place.Key, place.Value);
        scheduling = args.Contains("--schedule");
        if (scheduling && (clock == null && routine == null || args.Contains("--film") || args.Contains("--check-sight")))
            throw new NotSupportedException("Schedule sampling requires a supported exterior without recording.");
        if (args.SingleOrDefault(a => a.StartsWith("--watch-time=")) is { } length)
        {
            if (!args.Contains("--residents") || routine == null && island.Count == 0 || scheduling ||
               !int.TryParse(length[13..], out int seconds) || seconds <= 0)
                throw new ArgumentException("Provide positive seconds for --residents in Cyrodiil or Morrowind.");
            residentTicks = checked(60 * seconds);
        }
        testing = scheduling || args.Contains("--residents") && (clock != null || routine != null || island.Count > 0);
        if (tabletop || args.Contains("--survey") || args.Contains("--observe") || stops.Count > 1) BeginObservation(args);
        Profile(args);
        if (args.FirstOrDefault(s => s.StartsWith("--rays=")) is { } rays) InspectSurvey(rays[7..]);
        if (DisplayServer.GetName() == "headless" && !testing)
        {
            VerifyControls(world);
            if (args.Contains("--check-travel") && nextWorld < 0)
            {
                Filter("");
                int other = choices.FindIndex(c => maps[c.Map] == world && c.Place != place.Key);
                if (other < 0) throw new InvalidDataException("No second destination");
                Callable.From(() => Travel(other)).CallDeferred();
            }
            else
            {
                if (nextPlace != null && nextPlace != place.Key) throw new InvalidDataException("Destination mismatch");
                GetTree().Quit();
            }
        }
    }
}
