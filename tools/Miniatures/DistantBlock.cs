extern alias Native;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using Godot;

// Use a single static draw per original material over the full object block.
// Only blocks straddling a residency boundary need another set of indices.
// Keep CPU index ranges in memory, never read geometry back from the GPU.
internal sealed class DistantBlock(Landscape owner, Vector2I origin)
{
    private sealed record Layer(Godot.Collections.Array Arrays, int[] Indices,
        Material Material, FalloutDistantCell[] Runs);
    private readonly List<Layer> layers = [];
    private int present;
    private int lastMask;
    private MeshInstance3D node = null!;
    private ArrayMesh full = null!;
    private ArrayMesh? partial;

    internal int Triangles { get; private set; }
    internal bool Enabled(uint reference)
    {
        if (owner.Enabled(reference) is { } enabled) return enabled;
        GD.Print($"Unresolved distant reference {owner.Name}:{reference:X8}");
        return false;
    }

    internal void Register(Godot.Collections.Array arrays, int[] indices, Material material, FalloutDistantCell[] runs)
    {
        layers.Add(new(arrays, indices, material, runs));
        foreach (var part in runs) present |= 1 << (part.X * 4 + part.Y);
        Triangles += indices.Length / 3;
    }

    internal IEnumerable<Vector2I> Cells()
    {
        for (int n = 0; n < 16; n++) if ((present & (1 << n)) != 0) yield return origin + new Vector2I(n / 4, n % 4);
    }

    internal void Attach(ArrayMesh mesh, Node parent)
    {
        full = mesh;
        var axis = new Basis(Vector3.Right, -Mathf.Pi / 2).Scaled(Vector3.One / 4096);
        node = new MeshInstance3D
        {
            Mesh = mesh,
            Transform = new(axis, Vector3.Zero),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
        };
        node.SetMeta("opennv_distant", $"{owner.Name} {origin} {mesh.ResourceName}");
        parent.AddChild(node);
    }

    internal int Select(ISet<Vector2I> detailed)
    {
        int hide = 0;
        foreach (var cell in Cells())
        {
            if (!detailed.Contains(cell)) continue;
            var d = cell - origin;
            hide |= 1 << (4 * d.X + d.Y);
        }
        if (hide == lastMask) return 0;
        lastMask = hide;
        node.Visible = hide != present;
        node.Mesh = full;
        partial?.Dispose();
        partial = null;
        if (hide == 0 || hide == present) return 1;
        partial = new ArrayMesh();
        foreach (var layer in layers)
        {
            var ranges = layer.Runs.Where(r => (hide & (1 << (r.X * 4 + r.Y))) == 0).ToArray();
            if (ranges.Length == 0) continue;
            int[] indices = new int[ranges.Sum(r => r.Length)];
            int start = 0;
            foreach (var r in ranges)
            {
                Array.Copy(layer.Indices, r.Start, indices, start, r.Length);
                start += r.Length;
            }
            layer.Arrays[(int)Mesh.ArrayType.Index] = indices;
            partial.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, layer.Arrays);
            partial.SurfaceSetMaterial(partial.GetSurfaceCount() - 1, layer.Material);
        }
        node.Mesh = partial;
        return 1;
    }
}

public partial class Atlas
{
    private readonly HashSet<Vector2I> distantCells = [];
    private readonly List<DistantBlock> blocks = [];
    private readonly HashSet<Vector2I> outsideChild = [];
    private void ReadDistant(Landscape world, Archives archive)
    {
        var source = world;
        var files = archive.DistantFiles(world.Name).ToArray();
        if (files.Length == 0 && world.Surroundings != null)
        {
            source = world.Surroundings;
            files = archive.DistantFiles(source.Name).ToArray();
        }
        if (files.Length == 0) return;
        var used = new HashSet<Vector2I>();
        int rejected = 0;
        foreach (var path in files)
        {
            // The legacy ".high." files are subsets of the same block, not
            // additive geometry. Higher numbered levels cover larger regions.
            var key = path.Replace('/', '\\').Split('\\')[^1].ToLowerInvariant().Split('.');
            if (key.Length != 5 || !key[0].Equals(source.Name, StringComparison.OrdinalIgnoreCase)) continue;
            if (key[1] == "level4" && key[4] == "nif" && key[2].StartsWith('x') && key[3].StartsWith('y'))
            {
                key[2] = key[2][1..];
                key[3] = key[3][1..];
            }
            else if (key[1] != "4" || key[4] != "bto") continue;
            if (!int.TryParse(key[2], out int x) || !int.TryParse(key[3], out int y)) throw new InvalidDataException($"Invalid object block {path}");
            var origin = new Vector2I(x, y);
            if (!used.Add(origin)) throw new InvalidDataException($"Duplicate object block {path}");
            try
            {
                var block = new DistantBlock(source, origin);
                var mesh = new Scenery(archive, source.Paints, new(path, 0, null), block).Load(path);
                if (block.Cells().Any(distantCells.Contains)) throw new InvalidDataException("Overlapping distant cells");
                foreach (var cell in block.Cells())
                {
                    distantCells.Add(cell);
                    if (world != source && !world.Tiles.ContainsKey((cell.X, cell.Y)) && !cells.Contains(cell)) outsideChild.Add(cell);
                }
                block.Attach(mesh, this);
                blocks.Add(block);
            }
            catch (Exception e) when (e is IOException or InvalidDataException or KeyNotFoundException or
                ArgumentException or NotSupportedException or IndexOutOfRangeException or OverflowException)
            {
                rejected++;
                GD.Print($"Unsupported object block {path} {e.Message}");
            }
        }
        GD.Print($"Distant {source.Name} blocks={blocks.Count}/{used.Count} cells={distantCells.Count} triangles={blocks.Sum(b => b.Triangles)} rejected={rejected}");
    }

    private void ChangeDistance(ISet<Vector2I> wanted)
    {
        if (blocks.Count == 0) return;
        var detailed = wanted.Where(c => distantCells.Contains(c) && !outsideChild.Contains(c)).ToHashSet();
        int changed = blocks.Sum(b => b.Select(detailed));
        GD.Print($"Distance transition detailed={detailed.Count} far={distantCells.Count - detailed.Count} changed={changed}");
    }
}
