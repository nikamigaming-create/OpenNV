using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;

namespace OpenNV.Runtime.World.Cells;

// One patch per selected column. Resolve the three projections of a corner
// together, even when they came from different collision triangles or CELLs.
internal sealed class NativeHexSurface(NativeHexFloor floor)
{
    // Retain the six actual floor contacts gathered by the clearance test.
    // Two inline vectors keep the per-pad result allocation-free.
    internal readonly record struct Rim(Vector3 First, Vector3 Last)
    {
        internal float Height(int side) => side < 3 ? First[side] : Last[side - 3];
    }

    private readonly record struct Patch(Vector3 Center, Vector3 Gradient, Color Tint, Rim? Contact)
    {
        internal float Height(int i)
        {
            var plane = Center.Y + Gradient.Dot(Offsets[i]);
            return Contact is { } rim ? Math.Max(rim.Height(i), plane) : plane;
        }
    }

    private static readonly Vector3[] Offsets = Enumerable.Range(0, 6)
        .Select(i => Fo1HexMath.CornerOffset(i)).ToArray();
    // Neighbour across the edge from corner i to i + 1, in increasing angle.
    private static readonly Vector2I[] Across =
        [new(1, 0), new(0, 1), new(-1, 1), new(-1, 0), new(0, -1), new(1, -1)];
    private readonly Dictionary<Vector2I, Patch> _patches = [];

    internal void Clear() => _patches.Clear();

    internal void Add(Vector2I address, Vector3 stance, Vector3 normal, Color tint, Rim? contact = null)
    {
        // A capsule may have shifted inside this tile to stand on a stair.
        // Anchor its plane to the exact same XZ lattice that the mouse picks.
        var center = floor.Ground(address);
        var gradient = new Vector3(-normal.X, 0, -normal.Z) / normal.Y;
        center.Y = stance.Y + gradient.Dot(center - stance);
        _patches.Add(address, new(center, gradient * floor.Spacing, tint, contact));
    }

    private float Height(Vector2I address, in Patch patch, int i, float step)
    {
        float own = patch.Height(i);
        float a = _patches.TryGetValue(address + Across[i], out var next) ? next.Height((i + 4) % 6) : own;
        float b = _patches.TryGetValue(address + Across[(i + 5) % 6], out var previous) ? previous.Height((i + 2) % 6) : own;
        // Take the upper envelope to stay above the ground. Join a chain of
        // small differences consistently from all three sides, never a cliff.
        if (b < a) (a, b) = (b, a);
        var height = a - own <= step ? Math.Max(own, a) : own;
        return b - height <= step ? Math.Max(height, b) : height;
    }

    internal (Transform3D Transform, Color Residual, Color Tint) InstanceAt(Vector2I address, float step)
    {
        var patch = _patches[address];
        Span<float> lift = stackalloc float[6];
        for (int i = 0; i < lift.Length; ++i)
            lift[i] = (Height(address, patch, i, step) - patch.Center.Y) / floor.Spacing;
        return TacticalGridMesh.Encode(patch.Center, lift, patch.Tint, floor.Spacing);
    }

    internal void Draw(MultiMesh mesh, float step)
    {
        TacticalGridMesh.Capacity(mesh, _patches.Count);
        int index = 0;
        foreach (var address in _patches.Keys)
        {
            var (transform, residual, tint) = InstanceAt(address, step);
            mesh.SetInstanceTransform(index, transform);
            mesh.SetInstanceCustomData(index, residual);
            mesh.SetInstanceColor(index++, tint);
        }
    }
}
