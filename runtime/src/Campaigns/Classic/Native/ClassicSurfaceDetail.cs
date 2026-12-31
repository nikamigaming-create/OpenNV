using Godot;
using OpenNV.Runtime.Campaigns.Fallout1;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// Surface relief for the installed floor and exposed cave-wall edges. No object,
/// occupancy, light or interaction is inferred from the decorative tessellation.
/// </summary>
internal sealed class ClassicSurfaceDetail
{
    private readonly record struct Batch(int X, int Z, string Level, int Shape, bool Wall);
    private readonly Dictionary<Batch, List<Transform3D>> _batches = [];

    // The shared scene exporter expands MultiMeshes into individual triangles.
    // Select a sampled shell by physical size before batching, independent of
    // camera distance. The detailed sculpt remains available for large pieces.
    internal static string StoneLevel(Vector3 radii)
    {
        if (!radii.IsFinite() || radii.X <= 0 || radii.Y <= 0 || radii.Z <= 0)
            throw new InvalidDataException("Surface detail needs positive finite radii.");
        return Math.Max(radii.X, Math.Max(radii.Y, radii.Z)) switch
        {
            <= .09f => "grain",
            <= .26f => "chip",
            <= .82f => "fragment",
            _ => "shard"
        };
    }

    private void Fragment(Random random, Vector3 center, Vector3 radii, bool wall = false)
    {
        const int chunkSize = 24;
        var chunk = new Batch(Mathf.FloorToInt(center.X / chunkSize), Mathf.FloorToInt(center.Z / chunkSize), StoneLevel(radii), random.Next(4), wall);
        if (!_batches.TryGetValue(chunk, out var transforms)) _batches.Add(chunk, transforms = []);
        var orientation = new Basis(Vector3.Up, Mathf.Tau * random.NextSingle());
        transforms.Add(new(orientation * Basis.FromScale(radii), center));
    }

    internal void AddSoil(int[] squares, float density)
    {
        if (!float.IsFinite(density) || density is < 0 or > 1)
            throw new InvalidDataException("Ground gravel coverage is outside [0,1].");
        foreach (var square in squares)
        {
            var random = new Random(square + 17);
            if (random.NextSingle() > density) continue;
            var center = Fo1HexMath.FloorPatchCenter(square);
            center.X += (random.NextSingle() - .5f) * 1.2f;
            center.Z += (random.NextSingle() - .5f) * 1.4f;
            var count = random.Next(4, 12);
            for (var i = 0; i < count; i++)
            {
                var r = .011f + .077f * Mathf.Pow(random.NextSingle(), 3);
                var distance = random.NextSingle() * Math.Min(.52f, .13f + i * .05f);
                var point = center + Vector3.Right.Rotated(Vector3.Up, random.NextSingle() * Mathf.Tau) * distance;
                Fragment(random, point + Vector3.Down * (.15f * r), new(r, .39f * r, .75f * r));
            }
        }
    }

    internal void AddMasonry(int tile, Aabb wall, IReadOnlySet<int> covered)
    {
        // Eroded aggregate collects at the exposed margin of a stone course.
        // Project fragments only onto equal-height, covered paving.
        for (var face = 0; face < 4; face++)
        {
            var random = new Random(tile * 17 + face);
            if (random.NextSingle() < .49f) continue;
            var xFace = face < 2;
            var normal = (face % 2 == 0 ? 1 : -1) * (xFace ? Vector3.Right : Vector3.Back);
            var tangent = normal.Cross(Vector3.Up);
            var width = xFace ? wall.Size.Z : wall.Size.X;
            var origin = wall.GetCenter() + normal * (xFace ? wall.Size.X : wall.Size.Z) * .5f;
            origin.Y = 0;
            for (var i = 0; i < 13; i++)
            {
                var r = .012f + .137f * Mathf.Pow(random.NextSingle(), 3);
                var from = origin + tangent * (width * (random.NextSingle() - .5f));
                var at = from + normal * (.02f + .48f * Mathf.Pow(random.NextSingle(), 2) - r * .34f);
                var nearest = Fo1HexMath.NearestTile(at);
                if (nearest < 0 || !covered.Contains(Fo1HexMath.FloorIndex(nearest))) continue;
                Fragment(random, at + Vector3.Down * (.085f * r), new(r, .58f * r, r * .81f));
            }
        }
    }

    internal void AddFractures(IReadOnlyDictionary<int, float> walls)
    {
        foreach (var (tile, height) in walls)
        {
            var center = Fo1HexMath.Center(tile);
            for (var i = 0; i < 6; i++)
            {
                var adjacent = Fo1HexMath.TileInDirection(tile, i);
                if (adjacent < 0 || walls.ContainsKey(adjacent)) continue;
                var outward = (Fo1HexMath.Center(adjacent) - center).Normalized();
                var tangent = outward.Cross(Vector3.Up);
                var random = new Random(31 * tile + i);
                float Variation() => random.NextSingle() - .5f;
                // The joints start inside the wall, breaking the vertical silhouette.
                for (var y = 0f; y < height;)
                {
                    var width = .31f + .33f * random.NextSingle();
                    var rise = .18f + .63f * random.NextSingle();
                    var overhang = y < .4f || y + rise >= height ? .12f : -.04f;
                    var at = center + outward * (.48f + overhang - .56f * width) + tangent * (.38f * Variation());
                    at.Y = y - .14f;
                    Fragment(random, at, new(width, rise, width * .84f), true);
                    y += rise * (1.28f + Variation() * .42f);
                }
                // Coarser fragments collect next to the face. Fine grains run
                // out into the dust but never supply a movement or picking hit.
                for (var j = 0; j < 12; j++)
                {
                    var spread = random.NextSingle();
                    var radius = .022f + .23f * (1 - spread) * random.NextSingle();
                    var at = center + outward * (.59f + .71f * spread) + tangent * (.66f * Variation());
                    at.Y = -.19f * radius;
                    Fragment(random, at, new(radius, radius * .75f, radius * .86f), true);
                }
            }
        }
    }

    internal void Attach(Node3D parent, Material ground, Material? wallMaterial)
    {
        if (_batches.Count == 0) return;
        var group = new Node3D { Name = "ClassicSurfaceRelief" };
        parent.AddChild(group);
        var shapes = new Dictionary<(string Level, int Shape), Mesh>();
        foreach (var (key, instances) in _batches)
        {
            if (!shapes.TryGetValue((key.Level, key.Shape), out var mesh))
            {
                var model = ClassicAuthoredScenery.LoadModel($"res://assets/classic/geology/{key.Level}_{key.Shape + 1}.glb");
                try
                {
                    var shape = model.FindChildren("*", "MeshInstance3D", true, false).Prepend(model).OfType<MeshInstance3D>().Single();
                    if (!shape.Transform.IsEqualApprox(Transform3D.Identity))
                        throw new InvalidDataException("Stone fragment must be exported in local meters.");
                    shapes.Add((key.Level, key.Shape), mesh = shape.Mesh);
                }
                finally { model.Free(); }
            }
            var batch = NativeHold.Keep(new MultiMesh
            {
                Mesh = mesh,
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                InstanceCount = instances.Count
            });
            for (var i = 0; i < instances.Count; i++) batch.SetInstanceTransform(i, instances[i]);
            group.AddChild(new MultiMeshInstance3D
            {
                Multimesh = batch,
                Layers = ClassicWorldPreview.ModelLayer,
                MaterialOverride = key.Wall ? wallMaterial : ground,
                VisibilityRangeEnd = key.Wall ? 78 : 38,
                VisibilityRangeEndMargin = 5,
                CastShadow = key.Wall ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off
            });
        }
        group.SetMeta("wall_fragments", _batches.Where(pair => pair.Key.Wall).Sum(pair => pair.Value.Count));
        group.SetMeta("ground_fragments", _batches.Where(pair => !pair.Key.Wall).Sum(pair => pair.Value.Count));
    }
}
