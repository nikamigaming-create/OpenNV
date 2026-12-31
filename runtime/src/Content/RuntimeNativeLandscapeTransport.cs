using OpenNV.Runtime.SceneGraph;
using Godot;
using System.Runtime.CompilerServices;
using System.Collections.Concurrent;

namespace OpenNV.Runtime.Content;

/// <summary>
/// The land of one loaded cell: what bodies stand on and bullets hit, and what keeps the sun away. It is not drawn itself; the ground of the
/// whole world lies in exactly the same place.
/// </summary>
internal partial class RuntimeNativeLandscapeTransport : Node3D
{
    internal required FalloutLandscapeTransport Source { get; init; }
    internal required MeshInstance3D Geometry { get; init; }
    internal required FalloutLandscapeImpactMaterial ImpactMaterials { get; init; }
    internal required float GameUnitsToMeters { get; init; }
}

internal static class RuntimeNativeLandscapeTransportBuilder
{
    private const int QuadrantSide = 2;
    private const int QuadrantLastVertex = FalloutLandscapeTransportResolver.QuadrantVertexSide - 1;

    internal sealed record Prepared(Vector3[] Faces, int[] FaceMaterials, FalloutLandscapeImpactMaterial ImpactMaterials);
    private static readonly ConditionalWeakTable<FalloutLandscapeTransport, ConcurrentDictionary<float, Prepared>> PreparedMeshes = new();

    // No native objects or rendering calls: this path runs on content workers.
    internal static Prepared Prepare(FalloutLandscapeTransport source, float gameUnitsToMeters)
    {
        if (!float.IsFinite(gameUnitsToMeters) || gameUnitsToMeters <= 0.0f)
            throw new ArgumentOutOfRangeException(
                nameof(gameUnitsToMeters), "Native LAND scale must be finite and positive.");
        if (source.BaseLayers.Count != QuadrantSide * QuadrantSide ||
            source.BaseLayers.Select(value => value.Quadrant).Distinct().Count() !=
            QuadrantSide * QuadrantSide)
            throw new NotSupportedException(
                $"Native LAND {source.Landscape} has incomplete base-quadrant transport.");
        return PreparedMeshes.GetOrCreateValue(source).GetOrAdd(gameUnitsToMeters, units =>
        {
            var corners = FalloutLandscapeTriangles.Of(QuadrantLastVertex);
            var faces = new Vector3[QuadrantSide * QuadrantSide * corners.Length];
            var faceMaterials = new List<int>(faces.Length / 3);
            var cursor = 0;
            for (byte q = 0; q < QuadrantSide * QuadrantSide; q++)
            {
                var points = Points(source, q, units);
                foreach (var corner in corners) faces[cursor++] = points[corner];
                var layers = source.AlphaLayers.Where(layer => layer.Quadrant == q).OrderBy(layer => layer.LayerIndex).ToArray();
                var basis = source.BaseLayers.Single(layer => layer.Quadrant == q);
                var materials = new[] { basis }.Concat(layers).Select(layer => (int?)source.Textures[layer.Texture].Physics?.Material ?? -1).ToArray();
                faceMaterials.AddRange(FalloutLandscapeMaterialInputs.CollisionMaterials(FalloutLandscapeMaterialInputs.Weights(layers), materials, corners));
            }
            return new(faces, faceMaterials.ToArray(), new(source));
        });
    }

    internal sealed class Assembly : IDisposable
    {
        private readonly IEnumerator<bool> _steps;
        private RuntimeNativeLandscapeTransport? _result;
        private bool _done;
        internal Assembly(FalloutLandscapeTransport source, float units)
        {
            _steps = BuildSteps(source, units, result => _result = result).GetEnumerator();
        }
        internal bool Advance() => _done || (_done = !_steps.MoveNext());
        internal RuntimeNativeLandscapeTransport Take()
        {
            if (!_done || _result is null) throw new InvalidOperationException("LAND publication is incomplete.");
            var result = _result;
            _result = null;
            return result;
        }
        public void Dispose()
        {
            _steps.Dispose();
            _result?.Free();
            _result = null;
        }
    }

    internal static RuntimeNativeLandscapeTransport Build(FalloutLandscapeTransport source, float units)
    {
        using var assembly = new Assembly(source, units);
        while (!assembly.Advance()) { }
        return assembly.Take();
    }

    private static IEnumerable<bool> BuildSteps(FalloutLandscapeTransport source, float gameUnitsToMeters, Action<RuntimeNativeLandscapeTransport> complete)
    {
        var prepared = Prepare(source, gameUnitsToMeters);
        using var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = prepared.Faces;
        using var mesh = new ArrayMesh();
        mesh.AddTriangles(arrays);
        Presentation.Rendering.RayTracing.NativeRayShape.Attach(mesh, prepared.Faces, [.. Enumerable.Range(0, prepared.Faces.Length)]);
        using var collisionResource = new ConcavePolygonShape3D { Data = prepared.Faces };
        yield return false;
        var geometry = new MeshInstance3D
        {
            Name = $"LAND_Geometry_{source.Landscape}",
            Mesh = mesh,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly,
        };
        var root = new RuntimeNativeLandscapeTransport
        {
            Name = $"NativeLAND_{source.Landscape}",
            Source = source,
            Geometry = geometry,
            ImpactMaterials = prepared.ImpactMaterials,
            GameUnitsToMeters = gameUnitsToMeters,
        };
        var transferred = false;
        root.AddChild(geometry);
        try
        {
            root.SetMeta("opennv_land", source.Landscape.ToString());
            root.SetMeta("opennv_land_cell", source.ActiveCell.ToString());
            root.SetMeta("opennv_land_world", source.Worldspace.ToString());
            root.SetMeta("opennv_source", "live-retail-files");
            var collision = new StaticBody3D { Name = "LandscapeCollision" };
            var collisionShape = new CollisionShape3D { Shape = collisionResource };
            collisionShape.SetMeta("opennv_havok_face_materials", prepared.FaceMaterials);
            geometry.SetMeta("opennv_land_impact_material_owner", "source-point-nearest-vertex-texture-weight");
            collision.AddChild(collisionShape);
            root.AddChild(collision);
            complete(root);
            transferred = true;
        }
        finally
        {
            if (!transferred) root.Free();
        }
    }

    private static Vector3[] Points(FalloutLandscapeTransport source, byte quadrant, float gameUnitsToMeters)
    {
        const int side = FalloutLandscapeTransportResolver.QuadrantVertexSide;
        var west = quadrant % QuadrantSide * QuadrantLastVertex;
        var south = quadrant / QuadrantSide * QuadrantLastVertex;
        var cellX = source.ActiveCoordinates.X * FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits;
        var cellY = source.ActiveCoordinates.Y * FalloutLandscapeTransportResolver.ExteriorCellSideGameUnits;
        var points = new Vector3[side * side];
        for (var at = 0; at < points.Length; at++)
        {
            var (x, y) = (west + at % side, south + at / side);
            points[at] = new Vector3(cellX + x * FalloutLandscapeTransportResolver.VertexSpacingGameUnits,
                source.Heights[y * FalloutLandscapeTransportResolver.VertexSide + x],
                -(cellY + y * FalloutLandscapeTransportResolver.VertexSpacingGameUnits)) * gameUnitsToMeters;
        }
        return points;
    }
}
