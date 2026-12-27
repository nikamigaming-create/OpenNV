using System.Text.Json;
using Godot;

namespace OpenNV.Runtime.Tools;

/// <summary>
/// Measure the first pose of a private reel. Each pixel casts a ray through the actual camera
/// into the skinned triangles. A bounding rectangle around each triangle keeps the work local.
/// The colour buffer's alpha provides a separate check for a misplaced lens or an incomplete surface.
/// The baked skeleton excludes active expression deltas and alpha cutouts. Report them as differences.
/// </summary>
internal static class CastSight
{
    internal static void Measure(Node3D actor, Camera3D camera, Image picture, string file, Vector2I size)
    {
        var (width, height) = (size.X, size.Y);
        var distance = new float[width * height];
        var label = new byte[distance.Length];
        var rest = new Vector3[distance.Length];
        var surfaces = new List<string> { "air" };
        var finishes = new List<object>();
        var focus = .5f * height / Mathf.Tan(Mathf.DegToRad(camera.Fov) / 2);
        var lens = camera.GetCameraTransform();
        var from = lens.AffineInverse();
        var triangles = 0;
        var expressive = 0;
        foreach (var mesh in actor.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (!mesh.IsVisibleInTree() || mesh.Mesh is null || (camera.CullMask & mesh.Layers) == 0) continue;
            if (Enumerable.Range(0, mesh.GetBlendShapeCount()).Any(i => Math.Abs(mesh.GetBlendShapeValue(i)) > .0001f)) expressive++;
            using var posed = mesh.Skin is null ? null : mesh.BakeMeshFromCurrentSkeletonPose();
            if (mesh.Skin is not null && posed is null) throw new InvalidDataException($"Cannot measure {mesh.Name} in its pose.");
            var faces = (posed ?? mesh.Mesh).GetFaces();
            var original = posed is null ? faces : mesh.Mesh.GetFaces();
            if (original.Length != faces.Length) throw new InvalidDataException($"Lost topology measuring {mesh.Name}.");
            var transform = from * mesh.GlobalTransform;
            var id = checked((byte)surfaces.Count);
            surfaces.Add(mesh.Name.ToString());
            for (var surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
            {
                if (mesh.GetActiveMaterial(surface) is not BaseMaterial3D material) continue;
                finishes.Add(new
                {
                    id,
                    surface,
                    name = material.ResourceName,
                    albedo = material.AlbedoColor.ToHtml(false),
                    metallic = material.Metallic,
                    specular = material.MetallicSpecular,
                    roughness = material.Roughness,
                    scattering = material.SubsurfScatterEnabled,
                    normal = material.NormalEnabled ? material.NormalScale : 0,
                    vertexColor = material.VertexColorUseAsAlbedo,
                });
            }
            for (var i = 0; i < faces.Length; i += 3)
                Test(transform * faces[i], transform * faces[i + 1], transform * faces[i + 2], id, original[i], original[i + 1], original[i + 2]);
        }
        var pixels = picture.GetData();
        var both = 0;
        var either = 0;
        for (var i = 0; i < distance.Length; i++)
        {
            var visible = pixels[i * 4 + 3] >= 128;
            var hit = distance[i] > 0;
            if (visible || hit) either++;
            if (visible && hit) both++;
        }
        if (both == 0) throw new InvalidDataException("No visible skinned triangles at the camera.");
        var agreement = both / (double)either;
        using (var output = new BinaryWriter(File.Create(file + ".depth")))
        {
            foreach (var z in distance) output.Write(z);
            output.Write(label);
            foreach (var p in rest)
            {
                output.Write(p.X);
                output.Write(p.Y);
                output.Write(p.Z);
            }
        }
        float[] Point(Vector3 p) => [p.X, p.Y, p.Z];

        float[][] Attitude(Skeleton3D skeleton, int index)
        {
            var frame = (from * skeleton.GlobalTransform).Basis.Orthonormalized();
            var pose = skeleton.GetBoneGlobalPose(index).Basis.Orthonormalized();
            var reference = skeleton.GetBoneGlobalRest(index).Basis.Orthonormalized();
            var aim = frame * pose * reference.Inverse();
            return [Point(aim.X), Point(aim.Y), Point(aim.Z)];
        }
        // Keep pivots independent of the skin. A clean silhouette can still conceal crossed
        // elbows behind a chest or a rigid attachment that followed the wrong parent.
        var joints = actor.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>()
            .Select(skeleton => new
            {
                name = skeleton.Name.ToString(),
                bones = Enumerable.Range(0, skeleton.GetBoneCount()).Select(index => new
                {
                    name = skeleton.GetBoneName(index).ToString(),
                    parent = skeleton.GetBoneParent(index),
                    at = Point(from * skeleton.GlobalTransform * skeleton.GetBoneGlobalPose(index).Origin),
                    axes = Attitude(skeleton, index),
                    rest = Point(from * skeleton.GlobalTransform * skeleton.GetBoneGlobalRest(index).Origin)
                }).ToArray()
            }).ToArray();
        File.WriteAllText(file + ".lens", JsonSerializer.Serialize(new
        {
            width,
            height,
            focus,
            surfaces,
            finishes,
            joints,
            triangles,
            expressive,
            both,
            either,
            agreement,
            eye = Point(lens.Origin),
            axis = Point(lens.Basis.Z),
            right = Point(lens.Basis.X),
            up = Point(lens.Basis.Y),
            speaker = Point(from * ((Campaigns.Classic.Native.IClassicSpeaker)actor).FacePosition),
        }));
        GD.Print(FormattableString.Invariant($"OPENNV_CAST_SIGHT meshes={surfaces.Count - 1} triangles={triangles} hits={both} agreement={agreement:F4} expressionMeshes={expressive}"));

        Vector2 Project(Vector3 p) => new(width * .5f - p.X * focus / p.Z, height * .5f + p.Y * focus / p.Z);

        void Test(Vector3 a, Vector3 b, Vector3 c, byte id, Vector3 originalA, Vector3 originalB, Vector3 originalC)
        {
            if (Math.Max(a.Z, Math.Max(b.Z, c.Z)) >= -camera.Near) return;
            var (pa, pb, pc) = (Project(a), Project(b), Project(c));
            var low = pa.Min(pb).Min(pc);
            var high = pa.Max(pb).Max(pc);
            var x0 = Math.Max(0, Mathf.FloorToInt(low.X));
            var y0 = Math.Max(0, Mathf.FloorToInt(low.Y));
            var x1 = Math.Min(width - 1, Mathf.CeilToInt(high.X));
            var y1 = Math.Min(height - 1, Mathf.CeilToInt(high.Y));
            if (x0 > x1 || y0 > y1) return;
            triangles++;
            var ab = b - a;
            var ac = c - a;
            var normal = ab.Cross(ac);
            var h = -a.Dot(normal);
            var edgeU = a.Cross(ac);
            var edgeV = ab.Cross(a);
            for (var y = y0; y <= y1; y++)
                for (var x = x0; x <= x1; x++)
                {
                    var ray = new Vector3((x + .5f - width * .5f) / focus, (height * .5f - y - .5f) / focus, -1);
                    var det = -ray.Dot(normal);
                    if (Math.Abs(det) < 1e-12f) continue;
                    var z = h / det;
                    var i = y * width + x;
                    if (z <= 0 || distance[i] > 0 && z >= distance[i]) continue;
                    var u = ray.Dot(edgeU) / det;
                    var v = ray.Dot(edgeV) / det;
                    if (u < 0 || v < 0 || u + v > 1) continue;
                    distance[i] = z;
                    label[i] = id;
                    rest[i] = (1 - u - v) * originalA + u * originalB + v * originalC;
                }
        }
    }
}
