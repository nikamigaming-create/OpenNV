using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.World.Cells;

public partial class NativeLocomotionAudit
{
    private static void CheckSharedEdges(float spacing)
    {
        var floor = new NativeHexFloor(spacing);
        var drawing = new NativeHexSurface(floor);
        var grid = TacticalGridMesh.Create("EdgeCheck");
        try
        {
            var mesh = grid.Multimesh;
            var origin = new Vector2I(-935, 1072);
            var addresses = NativeHexFloor.Sides.Select(side => origin + side).Prepend(origin).ToArray();
            var expected = new Dictionary<Vector2I, float>();
            for (int pass = 0; pass < 3; pass++)
            {
                drawing.Clear();
                bool split = pass == 2;
                for (int i = 0; i < addresses.Length; ++i)
                {
                    var address = addresses[pass == 1 ? addresses.Length - 1 - i : i];
                    var side = address - origin;
                    var normal = new Vector3(side.X * .13f, 1, side.Y * .11f).Normalized();
                    var shift = new Vector3(.11f, 0, -.08f) * spacing;
                    shift.Y = -shift.Dot(normal) / normal.Y;
                    var stance = floor.Ground(address) + shift;
                    stance.Y += 75 + (split && address == origin ? 3 : (side.X - side.Y) * .04f);
                    drawing.Add(address, stance, normal, Colors.White);
                }
                drawing.Draw(mesh, .4f);
                if (mesh.VisibleInstanceCount != addresses.Length) throw new InvalidOperationException("Duplicate drawn column.");
                var corners = new Dictionary<Vector2I, float>();
                int shared = 0;
                for (int i = 0; i < mesh.VisibleInstanceCount; ++i)
                {
                    // The headless rendering server discards uploaded transforms.
                    // Decode the actual upload arguments there, read back on GPU runs.
                    var (tr, residual, _) = drawing.InstanceAt(addresses[i], .4f);
                    if (DisplayServer.GetName() != "headless")
                    {
                        tr = mesh.GetInstanceTransform(i);
                        residual = mesh.GetInstanceCustomData(i);
                    }
                    var address = floor.AddressFor(tr.Origin);
                    var ground = floor.Ground(address);
                    if (!addresses.Contains(address) || ground.X != tr.Origin.X || ground.Z != tr.Origin.Z)
                        throw new InvalidOperationException($"Shifted grid centre {address} {tr.Origin}.");
                    for (int j = 0; j < 6; ++j)
                    {
                        var vertex = Fo1HexMath.CornerOffset(j);
                        if (j >= 2) vertex.Y = residual[j - 2];
                        var p = tr * vertex;
                        if (split)
                        {
                            if (address == origin != (p.Y > 77))
                                throw new InvalidOperationException("Grid joined separate decks.");
                            continue;
                        }
                        var key = new Vector2I(Mathf.RoundToInt(p.X * 2 / (spacing * Fo1HexMath.CircumradiusMeters)),
                            Mathf.RoundToInt(p.Z * 2 / spacing));
                        if (pass == 1 && Math.Abs(expected[key] - p.Y) > .0001f)
                            throw new InvalidOperationException("Draw order changed a joint.");
                        if (corners.TryAdd(key, p.Y)) continue;
                        ++shared;
                        if (Math.Abs(corners[key] - p.Y) > .0001f)
                            throw new InvalidOperationException($"Uneven grid joint {address} {j} {corners[key]} {p.Y}.");
                    }
                }
                if (!split && (shared != 18 || corners.Count != 24))
                    throw new InvalidOperationException($"Incorrect number of shared corners {shared} {corners.Count}.");
                if (pass == 0) expected = corners;
            }
            drawing.Clear();
            var measured = new NativeHexSurface.Rim(new(3.07f, 3.02f, 3.11f), new(3.09f, 3.13f, 3.01f));
            drawing.Add(origin, floor.Ground(origin) + Vector3.Up * 3, Vector3.Up, Colors.White, measured);
            var (lifted, offsets, _) = drawing.InstanceAt(origin, .4f);
            for (var corner = 0; corner < 6; corner++)
            {
                var position = Fo1HexMath.CornerOffset(corner);
                if (corner >= 2) position.Y = offsets[corner - 2];
                if (Math.Abs((lifted * position).Y - measured.Height(corner) - .024f) > .0001f)
                    throw new InvalidDataException("A measured corner was buried or the spacing changed its height.");
            }
            GD.Print($"OPENNV_HEX_EDGES spacing={spacing} corners={expected.Count} joined=18 order=stable decks=separate");
        }
        finally { grid.Free(); }
    }
}
