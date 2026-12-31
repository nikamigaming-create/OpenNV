using Godot;
using OpenNV.Runtime.SceneGraph;

namespace OpenNV.Runtime.Campaigns.Classic.Native;

/// <summary>
/// One shadow for all the walls of a block. A town has two thousand pieces of wall that never move, and each light would
/// otherwise ask for every one of them by itself; the walls are still drawn piece by piece, only their shadow is joined.
/// </summary>
internal sealed partial class ClassicTownShadows : Node3D
{
    private const float Block = 24;
    private sealed record Piece(Node3D Wall, Vector3[] Corners) { internal bool Stands { get; set; } = true; }
    private readonly Dictionary<(int, int), (MeshInstance3D Drawn, List<Piece> Pieces)> _blocks = [];
    private readonly HashSet<(int, int)> _changed = [];
    internal int Joined { get; private set; }

    /// <summary>Takes over the shadow of every surface of these walls that nothing shines through.</summary>
    internal void Join(IEnumerable<Node3D> walls, uint layers)
    {
        Name = "TownShadows";
        foreach (var wall in walls)
        {
            var corners = new List<Vector3>();
            var taken = new List<GeometryInstance3D>();
            void Visit(Node3D node, Transform3D at)
            {
                if (node is Skeleton3D) return;
                if (node is MeshInstance3D { Skin: null, Mesh: { } mesh, Layers: not 0, CastShadow: GeometryInstance3D.ShadowCastingSetting.On, Visible: true } drawn &&
                    Enumerable.Range(0, mesh.GetSurfaceCount()).All(surface => Solid(drawn.GetActiveMaterial(surface))))
                {
                    foreach (var corner in mesh.GetFaces()) corners.Add(at * corner);
                    taken.Add(drawn);
                }
                foreach (var child in node.GetChildren().OfType<Node3D>()) Visit(child, at * child.Transform);
            }
            Visit(wall, wall.Transform);
            if (corners.Count == 0) continue;
            foreach (var drawn in taken) drawn.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            var place = ((int)MathF.Floor(wall.Position.X / Block), (int)MathF.Floor(wall.Position.Z / Block));
            if (!_blocks.TryGetValue(place, out var block))
            {
                block = (new MeshInstance3D { Name = $"Shadow_{place.Item1}_{place.Item2}", CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly, Layers = layers }, []);
                AddChild(block.Drawn);
                _blocks.Add(place, block);
            }
            var piece = new Piece(wall, [.. corners]) { Stands = wall.Visible };
            block.Pieces.Add(piece);
            Joined += taken.Count;
            // A wall that a script takes away takes its shadow with it.
            wall.VisibilityChanged += () =>
            {
                if (!IsInstanceValid(this) || piece.Stands == wall.Visible) return;
                piece.Stands = wall.Visible;
                if (_changed.Count == 0) Callable.From(Renew).CallDeferred();
                _changed.Add(place);
            };
        }
        foreach (var place in _blocks.Keys) _changed.Add(place);
        Renew();
    }

    private void Renew()
    {
        foreach (var place in _changed)
        {
            var (drawn, pieces) = _blocks[place];
            var corners = pieces.Where(piece => piece.Stands).SelectMany(piece => piece.Corners).ToArray();
            if (corners.Length == 0)
            {
                drawn.Mesh = null;
                continue;
            }
            using var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = corners;
            var mesh = NativeHold.Keep(new ArrayMesh());
            mesh.AddTriangles(arrays);
            // Walls are seen from both sides, so they shade from both.
            mesh.SurfaceSetMaterial(0, _dark ??= new StandardMaterial3D { CullMode = BaseMaterial3D.CullModeEnum.Disabled, ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded });
            drawn.Mesh = mesh;
        }
        _changed.Clear();
    }
    private static StandardMaterial3D? _dark;

    // The one place where a wall opens for whoever stands behind it is no hole in its shadow. A picture with holes of its own is.
    private static bool Solid(Material? material) => material switch
    {
        null => true,
        BaseMaterial3D plain => plain.Transparency == BaseMaterial3D.TransparencyEnum.Disabled && plain.BlendMode == BaseMaterial3D.BlendModeEnum.Mix,
        ShaderMaterial { Shader.Code: { } code } => !code.Contains("ALPHA") && !code.Contains("cull_front") && (code.Contains("reveal_player") || code.Split("discard").Length <= 2) && !code.Contains("VERTEX +=") && !code.Contains("TIME"),
        _ => false,
    };
}
