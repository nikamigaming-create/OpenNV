using Godot;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Presentation.Rendering;

/// <summary>The water of the cells that are loaded: one level sheet for each, where any of it could show above the ground.</summary>
internal sealed partial class RuntimeNativeWater : Node3D
{
    private sealed record Sheet(MeshInstance3D? Mesh, Aabb Reach, bool WithLand, FalloutFormKey? Kind = null);
    private readonly Dictionary<FalloutFormKey, Sheet> _sheets = [];
    private FalloutPluginStack _records = null!;
    private RuntimeLiveContentSource _content = null!;
    private float _units;
    private FalloutFormKey? _over;
    private static readonly List<RuntimeNativeWater> All = [];
    internal IEnumerable<(FalloutFormKey Cell, float Height)> Levels => _sheets.Where(row => row.Value.Mesh is not null).Select(row => (row.Key, row.Value.Reach.End.Y));

    /// <summary>Lays the water of these cells and takes away what belongs to others.</summary>
    internal static RuntimeNativeWater Lay(SceneGraph.NativeCellRoot root, FalloutPluginStack records, RuntimeLiveContentSource content, IReadOnlyList<FalloutCellDefinition> cells, float units, Aabb? room = null)
    {
        if (root.Water is not { } water) root.AddChild(root.Water = water = new RuntimeNativeWater { Name = "Water", _records = records, _content = content, _units = units });
        var wanted = cells.Select(cell => cell.FormKey).ToHashSet();
        var lands = root.Landscapes.ToDictionary(land => land.Source.ActiveCell, land => land.Source);
        foreach (var gone in water._sheets.Keys.Where(key => !wanted.Contains(key)).ToArray())
        {
            water._sheets[gone].Mesh?.QueueFree();
            water._sheets.Remove(gone);
        }
        foreach (var cell in cells)
        {
            lands.TryGetValue(cell.FormKey, out var land);
            if (water._sheets.TryGetValue(cell.FormKey, out var known))
            {
                if (known.WithLand == land is not null) continue;
                known.Mesh?.QueueFree();
                water._sheets.Remove(cell.FormKey);
            }
            water._sheets.Add(cell.FormKey, water.Make(cell, land, room));
        }
        return water;
    }

    private Sheet Make(FalloutCellDefinition cell, FalloutLandscapeTransport? land, Aabb? room)
    {
        try
        {
            if (FalloutWaterLook.InCell(_records, cell) is not var (level, kind) || land is { Heights.Length: > 0 } && land.Heights.Min() >= level) return new(null, default, land is not null);
            var height = level * _units;
            var side = 4096 * _units;
            Aabb reach;
            if (cell.Coordinates is { } at && cell.Worldspace is not null) reach = new(new(at.X * side, height - 1000, -(at.Y + 1) * side), new(side, 1000, side));
            else if (room is { } inside) reach = new(new(inside.Position.X, height - 1000, inside.Position.Z), new(inside.Size.X, 1000, inside.Size.Z));
            else return new(null, default, land is not null);
            var mesh = new MeshInstance3D
            {
                Name = $"Water_{cell.FormKey}".Replace(':', '_').Replace('.', '_'),
                Mesh = NativeHold.Keep(new PlaneMesh { Size = new(reach.Size.X, reach.Size.Z) }),
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                Position = new(reach.GetCenter().X, height, reach.GetCenter().Z),
                MaterialOverride = NativeWaterMaterial.For(_records, _content, kind, _units, false)
            };
            AddChild(mesh);
            if (cell.Worldspace is not null) NativeExteriorDetailBlend.MarkLand(mesh);
            return new(mesh, reach, land is not null, kind);
        }
        catch (Exception error) when (error is InvalidDataException or NotSupportedException or IOException)
        {
            GD.PushError($"OPENNV_WATER_DIVERGENCE cell={cell.FormKey}: {error.Message}");
            return new(null, default, land is not null);
        }
    }

    /// <summary>A placed pool: the shapes of its own model, filled with its own water.</summary>
    internal static Node3D Pool(FalloutPluginStack records, RuntimeLiveContentSource content, FalloutFormKey pool, FalloutNifFile model, float units)
    {
        var kind = FalloutWaterLook.Placed(records, pool);
        var result = new RuntimeNativePool { Name = "Pool", Kind = kind };
        var material = NativeWaterMaterial.For(records, content, kind, units, false);
        void Walk(int block, Transform3D at)
        {
            if (block < 0) return;
            if (model.Blocks[block].TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape")
            {
                if (Shape(model, model.ReadGeometry(block), units) is not { } mesh) return;
                result.AddChild(new MeshInstance3D { Name = $"Pool_{block}", Mesh = mesh, Transform = at * Local(model.ReadGeometry(block).Transform, units), MaterialOverride = material, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
            }
            else if (model.Blocks[block].TypeName.EndsWith("Node", StringComparison.Ordinal))
            {
                var node = model.ReadNode(block);
                foreach (var child in node.Children) Walk(child, at * Local(node.Transform, units));
            }
        }
        foreach (var root in model.Roots) Walk(root, Transform3D.Identity);
        return result;
    }

    internal static Transform3D Local(FalloutNifTransform transform, float units)
    {
        var r = transform.RotationRowMajor;
        Vector3 Row(float x, float y, float z) => GamebryoCoordinate.ConvertVector(new(r[0] * x + r[1] * y + r[2] * z, r[3] * x + r[4] * y + r[5] * z, r[6] * x + r[7] * y + r[8] * z)) * transform.Scale;
        return new(new Basis(Row(1, 0, 0), Row(0, 0, 1), Row(0, -1, 0)), GamebryoCoordinate.ConvertVector(new(transform.Translation.X, transform.Translation.Y, transform.Translation.Z)) * units);
    }

    internal static ArrayMesh? Shape(FalloutNifFile model, FalloutNifGeometry geometry, float units)
    {
        if (geometry.Data < 0 || model.ReadObject(geometry.Data) is not FalloutNifMeshData { Triangles.Length: > 0 } data) return null;
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = data.Vertices.Select(at => GamebryoCoordinate.ConvertVector(new(at.X, at.Y, at.Z)) * units).ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = Enumerable.Repeat(Vector3.Up, data.Vertices.Length).ToArray();
        // Water is seen from above whichever way its triangles were wound.
        arrays[(int)Mesh.ArrayType.Index] = data.Triangles.SelectMany(row =>
        {
            var (a, b, c) = (data.Vertices[row.A], data.Vertices[row.B], data.Vertices[row.C]);
            var up = (b.X - a.X) * (c.Y - a.Y) - (b.Y - a.Y) * (c.X - a.X);
            return up > 0 ? new int[] { row.A, row.C, row.B } : [row.A, row.B, row.C];
        }).ToArray();
        var mesh = NativeHold.Keep(new ArrayMesh());
        mesh.AddTriangles(arrays);
        return mesh;
    }

    /// <summary>How high the water stands over this spot and what kind it is, or null where there is none. The highest of several counts.</summary>
    internal static (float Level, FalloutFormKey Kind)? Over(Node3D who, Vector3 at, uint solid)
    {
        (float Level, FalloutFormKey Kind)? found = null;
        var here = who.GetWorld3D();
        foreach (var water in All)
        {
            if (!water.IsVisibleInTree() || water.GetWorld3D() != here) continue;
            foreach (var sheet in water._sheets.Values)
                if (sheet is { Mesh: not null, Kind: { } kind } && at.X >= sheet.Reach.Position.X && at.X < sheet.Reach.End.X && at.Z >= sheet.Reach.Position.Z && at.Z < sheet.Reach.End.Z &&
                    !(found?.Level >= sheet.Reach.End.Y)) found = (sheet.Reach.End.Y, kind);
        }
        return RuntimeNativePool.Over(who, at, solid, found);
    }

    public override void _EnterTree()
    {
        All.Add(this);
        ProcessMode = ProcessModeEnum.Always;
    }
    public override void _ExitTree()
    {
        All.Remove(this);
        if (_over is not null)
        {
            _over = null;
            NativeNifMaterialEnvironment.Submerge(null, _units);
        }
    }

    /// <summary>Below the surface the water's own fog takes the place of the weather's.</summary>
    public override void _Process(double delta)
    {
        FalloutFormKey? over = null;
        if (IsVisibleInTree() && GetViewport()?.GetCamera3D() is { } camera)
        {
            var eye = camera.GlobalPosition;
            foreach (var sheet in _sheets.Values) if (sheet.Mesh is not null && sheet.Reach.HasPoint(eye))
            {
                over = _records.WaterNow(sheet.Kind!.Value);
                break;
            }
        }
        if (over == _over) return;
        _over = over;
        NativeNifMaterialEnvironment.Submerge(over is { } kind ? FalloutWaterLook.Read(_records, kind) : null, _units);
    }
}
