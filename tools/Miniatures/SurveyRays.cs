using Godot;
using System.Globalization;

public partial class Atlas
{
    private Dictionary<(MultiMesh, int), (Transform3D Pose, string Reference)>? submitted;

    // The dummy renderer cannot read back instance transforms. Retain them
    // only for an explicitly instrumented run, keyed by the actual draw.
    private void DrawInstance(MultiMesh batch, int index, Transform3D transform, string? identifier = null, uint reference = 0)
    {
        batch.SetInstanceTransform(index, transform);
        submitted?.Add((batch, index), (transform, identifier ?? reference.ToString("X8")));
    }

    // Trace actual triangles along a survey camera ray. Report intersections, not
    // visibility: alpha tests, skinning, terrain and pixel shading are independent.
    private void InspectSurvey(string request)
    {
        if (watch != null || closeShot || encoder != null || positions.Length == 0)
            throw new InvalidDataException("Survey rays require a survey without recording");
        var values = request.Split(',').Select(s => float.Parse(s, CultureInfo.InvariantCulture)).ToArray();
        if (values.Length < 3 || values.Length % 2 == 0 || values.Any(v => !float.IsFinite(v)) ||
            values[0] < 0 || values[0] >= SurveyLength || values.Skip(1).Any(v => v < 0 || v > 1))
            throw new InvalidDataException("Supply seconds and one or more normalised x,y pairs");
        Observe(values[0]);
        float slope = MathF.Tan(Mathf.DegToRad(camera.Fov * .5f));
        var origin = camera.GlobalPosition;
        var batches = FindChildren("*", "MultiMeshInstance3D", true, false).OfType<MultiMeshInstance3D>()
            .Where(n => n.IsVisibleInTree() && n.Multimesh?.Mesh is ArrayMesh).ToList();
        var pieces = FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
            .Where(n => n.IsVisibleInTree() && n.Mesh is ArrayMesh && (n.HasMeta("opennv_reference") || n.HasMeta("opennv_distant"))).ToList();
        GD.Print($"Survey rays {batches.Count} batches and {pieces.Count} individual pieces at {elapsed:F3}s, {origin}, FOV {camera.Fov}");
        for (int j = 1; j < values.Length; j += 2)
        {
            var ray = camera.GlobalBasis * new Vector3((2 * values[j] - 1) * slope * 16 / 9, (1 - 2 * values[j + 1]) * slope, -1);
            var hits = new List<(float Distance, string Surface)>();
            void Trace(ArrayMesh mesh, Transform3D pose, string reference)
            {
                if (pose.Basis.Determinant() == 0 || !(pose * mesh.GetAabb()).IntersectsSegment(origin, origin + ray * camera.Far)) return;
                var inverse = pose.AffineInverse();
                var from = inverse * origin;
                var to = inverse * (origin + ray * camera.Far);
                for (int i = 0; i < mesh.GetSurfaceCount(); i++)
                {
                    using var arrays = mesh.SurfaceGetArrays(i);
                    Vector3[] points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    int[] indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                    float near = float.PositiveInfinity;
                    for (int k = 0; k < indices.Length; k += 3)
                    {
                        var intersection = Geometry3D.SegmentIntersectsTriangle(from, to, points[indices[k]], points[indices[k + 1]], points[indices[k + 2]]);
                        if (intersection.VariantType == Variant.Type.Vector3)
                            near = Math.Min(near, origin.DistanceTo(pose * intersection.AsVector3()));
                    }
                    if (float.IsFinite(near)) hits.Add((near, $"{reference} {mesh.ResourceName} [{i}] {mesh.SurfaceGetName(i)}"));
                }
            }
            foreach (var node in batches)
            {
                var batch = node.Multimesh;
                var mesh = (ArrayMesh)batch.Mesh;
                for (int n = 0; n < batch.InstanceCount; n++)
                {
                    var entered = submitted![(batch, n)];
                    Trace(mesh, node.GlobalTransform * entered.Pose, entered.Reference);
                }
            }
            foreach (var node in pieces)
                Trace((ArrayMesh)node.Mesh, node.GlobalTransform, node.HasMeta("opennv_reference") ? node.GetMeta("opennv_reference").AsUInt32().ToString("X8")
                    : node.GetMeta("opennv_distant").AsString());
            GD.Print($"Ray {values[j]},{values[j + 1]}: {hits.Count} surfaces");
            foreach (var hit in hits.OrderBy(h => h.Distance).Take(5))
                GD.Print($"Hit {hit.Distance:F6} {hit.Surface}");
        }
    }
}
