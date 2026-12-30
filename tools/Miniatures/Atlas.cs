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
                byte[] sample = [0, 0, 128, 63, 2, 255, 253, 4, 0, 0, 0];
                if (!Landscape.Decode(sample, 2).SequenceEqual(new float[] { 3f / 16, 2f / 16, 0, 4f / 16 }))
                    throw new InvalidDataException("Delta test");
                foreach (var path in args.Skip(1))
                {
                    GD.Print(path);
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
            GD.PushError(e.ToString());
            GetTree().Quit(1);
        }
    }
    private void Start(string[] args)
    {
        var maps = catalog ??= Landscape.Read(args[0]);
        if (nextPlace != null) args[1] = nextPlace;
        var world = nextWorld >= 0 ? maps[nextWorld] : args.Length > 2 && !args[2].StartsWith("--") ? maps.Single(m => m.Name.Equals(args[2], StringComparison.OrdinalIgnoreCase)) :
            maps.FirstOrDefault(m => m.Name.Equals(args[1], StringComparison.OrdinalIgnoreCase)) ?? maps[0];
        var matches = world.Places.Where(p => p.Key.Contains(args[1], StringComparison.OrdinalIgnoreCase)).OrderBy(p => p.Key.Length).ToList();
        if (args[1] == "*" || matches.Count == 0)
        {
            GD.Print(string.Join(", ", world.Places.Keys.Order()));
            GetTree().Quit(args[1] == "*" ? 0 : 1);
            return;
        }
        var place = matches.First();
        country = world;
        stops.Add(place);
        foreach (string name in args.Where(s => s.StartsWith("--stop=")).Select(s => s[7..]))
            stops.Add(world.Places.Single(p => p.Key.Equals(name, StringComparison.OrdinalIgnoreCase)));
        GD.Print($"World placements {world.Objects.Count + world.References.Count}, missing transforms {world.MissingTransforms}");
        GD.Print($"{world.Name} {place} tiles={world.Tiles.Count} missing={world.Missing}");
        if (world.Side != 65)
        {
            DrawTown(args[0], world, place.Value);
        }
        if (world.Side == 65)
        {
            using var art = new MorrowindArt(Path.ChangeExtension(args[0], ".bsa"));
            LoadIsland(world, art, place.Value);
            int shown = 0, failed = 0, distant = 0, distantFailed = 0;
            var axis = new Basis(Vector3.Right, -Mathf.Pi / 2).Scaled(Vector3.One / 8192);
            bool Near(float[] p) => stops.Any(stop => Math.Abs(p[0] / 8192 - stop.Value.X) < 2 && Math.Abs(p[1] / 8192 - stop.Value.Y) < 2);
            var nearby = world.Objects.Where(o => Near(o.Pose)).ToList();
            foreach (var kind in nearby.GroupBy(o => world.Kinds.GetValueOrDefault(o.Id, "unknown")))
                GD.Print($"{kind.Key} {kind.Count()} models={kind.Count(o => world.Models.ContainsKey(o.Id))}");
            var selected = world.Objects.Where(o => world.Models.ContainsKey(o.Id) && !Path.GetFileName(world.Models[o.Id]).StartsWith("marker_", StringComparison.OrdinalIgnoreCase) &&
                (Near(o.Pose) || world.Kinds.GetValueOrDefault(o.Id) == "STAT"));
            foreach (var group in selected.GroupBy(o => world.Models[o.Id], StringComparer.OrdinalIgnoreCase))
            {
                ArrayMesh mesh;
                try { mesh = art.Load(group.Key); }
                catch (Exception ex) when (ex is IOException or InvalidDataException or KeyNotFoundException or IndexOutOfRangeException)
                {
                    failed += group.Count(o => Near(o.Pose));
                    distantFailed += group.Count(o => !Near(o.Pose));
                    GD.Print($"Unsupported {group.Key} {ex.Message}");
                    continue;
                }
                var instances = group.Where(o => Near(o.Pose) || mesh.GetAabb().Size.Length() * o.Scale >= 512).ToList();
                if (instances.Count == 0) continue;
                var batch = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = instances.Count };
                int i = 0;
                foreach (var o in instances)
                {
                    var p = o.Pose;
                    var rotation = Basis.FromEuler(new(-p[3], -p[4], -p[5]), EulerOrder.Zyx);
                    var transform = new Transform3D(axis * rotation.Scaled(Vector3.One * o.Scale), axis * new Vector3(p[0], p[1], p[2]));
                    batch.SetInstanceTransform(i++, transform);
                    if (Near(p)) RegisterScreen(mesh, transform);
                }
                shown += instances.Count(o => Near(o.Pose));
                distant += instances.Count(o => !Near(o.Pose));
                AddChild(new MultiMeshInstance3D { Multimesh = batch });
            }
            GD.Print($"Distant statics {distant}, unsupported distant {distantFailed}");
            PaintGround(world, art, place.Value);
            GD.Print($"Instanced {shown}, unsupported models {failed}, without model {nearby.Count() - shown - failed}, missing textures {art.MissingTextures}");
        }
        MakeMenu();
        Build(world, place.Key, place.Value);
        testing = args.Contains("--residents") && (clock != null || island.Count > 0);
        if (args.Contains("--observe") || stops.Count > 1) BeginObservation(args);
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
