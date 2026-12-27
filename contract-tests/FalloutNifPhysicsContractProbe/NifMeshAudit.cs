using System.Numerics;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

internal static class NifMeshAudit
{
    private sealed class Counts
    {
        public long Files { get; set; }
        public long Errors { get; set; }
        public long Blocks { get; set; }
        public long Geometry { get; set; }
        public long Data { get; set; }
        public long Vertices { get; set; }
        public long Triangles { get; set; }
        public long Degenerates { get; set; }
        public long OrphanVertices { get; set; }
        public long RecoveredFrames { get; set; }
        public long StripJoints { get; set; }
        public long Lighting83 { get; set; }
        public long BrokenUv { get; set; }
        public long ColorFaults { get; set; }
        public long BadNormals { get; set; }
        public long Reversed { get; set; }
        public long Invalid { get; set; }
        public long Outside { get; set; }
        public long Empty { get; set; }
        public long WithCollision { get; set; }
        public long Skinned { get; set; }
        public long RiggedFiles { get; set; }
        public long UBeforeV { get; set; }
        public long VBeforeU { get; set; }
        public long UNegative { get; set; }
        public long VNegative { get; set; }
        public long AmbiguousDirections { get; set; }
        public long NoDerivative { get; set; }

        public void Add(Counts n)
        {
            Files += n.Files;
            Errors += n.Errors;
            Blocks += n.Blocks;
            Geometry += n.Geometry;
            Data += n.Data;
            Vertices += n.Vertices;
            Triangles += n.Triangles;
            Degenerates += n.Degenerates;
            OrphanVertices += n.OrphanVertices;
            BadNormals += n.BadNormals;
            RecoveredFrames += n.RecoveredFrames;
            StripJoints += n.StripJoints;
            Lighting83 += n.Lighting83;
            BrokenUv += n.BrokenUv;
            ColorFaults += n.ColorFaults;
            Reversed += n.Reversed;
            Invalid += n.Invalid;
            Outside += n.Outside;
            Empty += n.Empty;
            WithCollision += n.WithCollision;
            Skinned += n.Skinned;
            RiggedFiles += n.RiggedFiles;
            UBeforeV += n.UBeforeV;
            VBeforeU += n.VBeforeU;
            UNegative += n.UNegative;
            VNegative += n.VNegative;
            AmbiguousDirections += n.AmbiguousDirections;
            NoDerivative += n.NoDerivative;
        }
    }

    private static Vector3 Vector(FalloutNifVector3 v) => new(v.X, v.Y, v.Z);

    private static bool Finite(FalloutNifVector3 v) =>
        float.IsFinite(v.X) && float.IsFinite(v.Y) && float.IsFinite(v.Z);

    private static bool WrongLength(int n, int count) => count != 0 && count != n;

    private static void InspectDirections(FalloutNifMeshData mesh, FalloutNifTriangle triangle,
        Vector3 edge1, Vector3 edge2, Counts result)
    {
        var n = mesh.Vertices.Length;
        if (mesh.Tangents.Length != n || mesh.Bitangents.Length != n ||
            mesh.TextureCoordinates.Length == 0 || mesh.TextureCoordinates[0].Length != n) return;
        var (a, b, c) = triangle;
        var tex = mesh.TextureCoordinates[0];
        var x = new Vector2(tex[b].U - tex[a].U, tex[b].V - tex[a].V);
        var y = new Vector2(tex[c].U - tex[a].U, tex[c].V - tex[a].V);
        var det = x.X * y.Y - x.Y * y.X;
        if (det == 0 || !float.IsFinite(det))
        {
            result.NoDerivative++;
            return;
        }
        var u = Vector3.Normalize(edge1 * y.Y - edge2 * x.Y) * Math.Sign(det);
        var v = Vector3.Normalize(edge2 * x.X - edge1 * y.X) * Math.Sign(det);
        // Measure the on-disk order independently of the renderer convention.
        var slot1 = Vector(mesh.BitangentFirst ? mesh.Bitangents[a] : mesh.Tangents[a]);
        var slot2 = Vector(mesh.BitangentFirst ? mesh.Tangents[a] : mesh.Bitangents[a]);
        var tu = Vector3.Dot(slot1, u);
        var tv = Vector3.Dot(slot1, v);
        var bu = Vector3.Dot(slot2, u);
        var bv = Vector3.Dot(slot2, v);
        var separation = Math.Abs(tu) + Math.Abs(bv) - Math.Abs(tv) - Math.Abs(bu);
        if (separation > .85f)
        {
            result.UBeforeV++;
            if (tu < 0) result.UNegative++;
            if (bv < 0) result.VNegative++;
        }
        else if (separation < -.85f)
        {
            result.VBeforeU++;
            if (bu < 0) result.UNegative++;
            if (tv < 0) result.VNegative++;
        }
        else result.AmbiguousDirections++;
    }

    private static void Inspect(FalloutNifMeshData mesh, Counts result)
    {
        var n = mesh.Vertices.Length;
        result.Data++;
        result.RecoveredFrames += mesh.FrameFaults.Count;
        result.Vertices += n;
        result.Triangles += mesh.Triangles.Length;
        if (!Finite(mesh.Center) || !float.IsFinite(mesh.Radius) || mesh.Radius < 0) result.Invalid++;
        if (WrongLength(n, mesh.Normals.Length) || WrongLength(n, mesh.Colors.Length) ||
            WrongLength(n, mesh.Tangents.Length) || WrongLength(n, mesh.Bitangents.Length)) result.Invalid++;
        foreach (var uv in mesh.TextureCoordinates)
        {
            if (uv.Length != n) result.Invalid++;
            foreach (var t in uv)
                if (!float.IsFinite(t.U) || !float.IsFinite(t.V))
                {
                    result.Invalid++;
                    result.BrokenUv++;
                }
        }
        foreach (var a in mesh.Colors)
            if (!float.IsFinite(a.R) || !float.IsFinite(a.G) || !float.IsFinite(a.B) || !float.IsFinite(a.A))
            {
                result.Invalid++;
                result.ColorFaults++;
            }
        foreach (var v in mesh.Tangents)
            if (!Finite(v)) result.Invalid++;
        foreach (var v in mesh.Bitangents)
            if (!Finite(v)) result.Invalid++;
        foreach (var v in mesh.Normals)
        {
            if (!Finite(v)) result.Invalid++;
            if (Math.Abs(Vector(v).LengthSquared() - 1f) > .02f) result.BadNormals++;
        }

        var limit = mesh.Radius + Math.Max(.001f, mesh.Radius * .0001f);
        foreach (var v in mesh.Vertices)
        {
            if (!Finite(v)) result.Invalid++;
            if (Vector3.DistanceSquared(Vector(v), Vector(mesh.Center)) > limit * limit) result.Outside++;
        }
        var seen = new bool[n];
        foreach (var t in mesh.Triangles)
        {
            if (t.A >= n || t.B >= n || t.C >= n)
            {
                result.Invalid++;
                continue;
            }
            seen[t.A] = seen[t.B] = seen[t.C] = true;
            if ((t.A == t.B || t.B == t.C || t.C == t.A) && mesh.Block.TypeName == "NiTriStripsData")
            {
                result.StripJoints++;
                continue;
            }
            var a = Vector(mesh.Vertices[t.A]);
            var cross = Vector3.Cross(Vector(mesh.Vertices[t.B]) - a, Vector(mesh.Vertices[t.C]) - a);
            var area = cross.Length();
            if (!float.IsFinite(area)) result.Invalid++;
            else if (area == 0) result.Degenerates++;
            else if (mesh.Normals.Length == n)
            {
                InspectDirections(mesh, t, Vector(mesh.Vertices[t.B]) - a, Vector(mesh.Vertices[t.C]) - a, result);
                var average = (Vector(mesh.Normals[t.A]) + Vector(mesh.Normals[t.B]) + Vector(mesh.Normals[t.C])) / 3f;
                if (Vector3.Dot(cross, average) < -.66f * area) result.Reversed++;
            }
        }
        foreach (bool referenced in seen)
            if (!referenced) result.OrphanVertices++;
    }

    private static void InspectFile(Counts entry, byte[] source, Dictionary<string, string> errors)
    {
        var nif = FalloutNifFile.Read(source);
        foreach (var b in nif.Blocks)
        {
            entry.Blocks++;
            if (b.TypeName is "bhkCollisionObject" or "bhkBlendCollisionObject" or "bhkPCollisionObject")
                entry.WithCollision = 1;
            if (nif.DeclaredUserVersion == 11 && !b.TypeName.Contains("TriShape", StringComparison.Ordinal)
                && b.TypeName is not ("NiTriStrips" or "NiTriStripsData")) continue;
            try
            {
                switch (nif.ReadObject(b.Index))
                {
                    case FalloutNifGeometry g:
                        entry.Geometry++;
                        if (g.SkinInstance >= 0) entry.Skinned++;
                        if (g.Data < 0 || nif.ReadObject(g.Data) is not FalloutNifMeshData) entry.Invalid++;
                        if (!Finite(g.Transform.Translation) || !float.IsFinite(g.Transform.Scale)
                            || !g.Transform.RotationRowMajor.All(float.IsFinite)) entry.Invalid++;
                        break;
                    case FalloutNifMeshData data:
                        Inspect(data, entry);
                        break;
                    case FalloutNifShaderProperty { Lighting83: not null } lighting:
                        entry.Lighting83++;
                        if (nif.ReadObject(lighting.TextureSet) is not FalloutNifShaderTextureSet) entry.Invalid++;
                        break;
                    case FalloutNifNode or FalloutNifAlphaProperty or FalloutNifShaderTextureSet:
                        break;
                    default:
                        throw new NotSupportedException($"Unhandled shape {b.TypeName}");
                }
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                entry.Errors++;
                errors.TryAdd(b.TypeName, error.Message);
            }
        }
        entry.Empty = entry.Triangles == 0 ? 1 : 0;
        entry.RiggedFiles = entry.Skinned > 0 ? 1 : 0;
    }

    internal static int Run(string[] paths)
    {
        var total = new Counts();
        foreach (var raw in paths)
        {
            var root = Path.GetFullPath(raw);
            var group = new Counts();
            void Entry(string name, string origin, Func<byte[]> read)
            {
                var entry = new Counts { Files = 1 };
                var errors = new Dictionary<string, string>();
                try
                {
                    InspectFile(entry, read(), errors);
                }
                catch (Exception error) when (error is not OutOfMemoryException)
                {
                    entry.Errors++;
                    errors.TryAdd("file", error.Message);
                }
                group.Add(entry);
                Console.WriteLine(JsonSerializer.Serialize(new { name, origin, entry, errors }));
            }
            try
            {
                foreach (var path in Directory.EnumerateFiles(root, "*.bsa").Order(StringComparer.OrdinalIgnoreCase))
                {
                    var origin = Path.GetFileName(path);
                    try
                    {
                        using var archive = new FalloutBsaArchive(path);
                        foreach (var name in archive.MemberPaths.Where(IsModel).OrderBy(n => archive.StoredExtent(n).Offset))
                            Entry(name, origin, () => archive.Read(name));
                    }
                    catch (Exception error) when (error is not OutOfMemoryException)
                    {
                        group.Errors++;
                        Console.WriteLine(JsonSerializer.Serialize(new { archive = origin, error = error.Message }));
                    }
                }
                foreach (var path in Directory.EnumerateFiles(root, "*", SearchOption.AllDirectories)
                    .Where(IsModel).Order(StringComparer.OrdinalIgnoreCase))
                    Entry(Path.GetRelativePath(root, path), "loose", () => File.ReadAllBytes(path));
            }
            catch (Exception error) when (error is not OutOfMemoryException)
            {
                group.Errors++;
                Console.WriteLine(JsonSerializer.Serialize(new { root = Path.GetFileName(root), error = error.Message }));
            }
            total.Add(group);
            Console.WriteLine(JsonSerializer.Serialize(new { root = Path.GetFileName(root), group }));
        }
        Console.WriteLine(JsonSerializer.Serialize(new { total }));
        return total.Files > 0 && total.Errors == 0 && total.Invalid == 0 ? 0 : 1;
    }

    private static bool IsModel(string path) => Path.GetExtension(path).ToLowerInvariant() is ".nif" or ".btr" or ".bto";

    internal static void Verify()
    {
        FalloutNifVector3[] points = [new(0, 0, 0), new(1, 0, 0), new(0, 1, 0)];
        FalloutNifVector3[] normal = [new(0, 0, 1), new(0, 0, 1), new(0, 0, 1)];
        var good = new FalloutNifMeshData(default!, points, normal, [], [], [], [], [new(0, 1, 2)], new(0, 0, 0), 1, 0, -1, 0, 0);
        var doubled = good with
        {
            TextureCoordinates = [[new(0, 0), new(1, 0), new(0, 1)], [new(float.NaN, 0), default, default]],
        };
        if (good.PrimaryCoordinates().Length != 0 || doubled.PrimaryCoordinates()[1].U != 1)
            throw new InvalidDataException("Spare UV channel broke primary UV binding.");
        doubled.TextureCoordinates[0][1] = new(float.NaN, 0);
        try
        {
            doubled.PrimaryCoordinates();
            throw new InvalidOperationException("A nonfinite primary UV reached the drawing path.");
        }
        catch (InvalidDataException) { }
        var first = new Counts();
        Inspect(good, first);
        if (first.Triangles != 1 || first.Vertices != 3 || first.Invalid != 0 || first.OrphanVertices != 0 ||
            first.Degenerates != 0 || first.Outside != 0 || first.Reversed != 0 || first.BadNormals != 0)
            throw new InvalidDataException("Valid triangle failed the mesh audit.");
        foreach (var flip in new[] { -1f, 1f })
        {
            var bad = new FalloutNifVector3(float.NaN, 0, float.PositiveInfinity);
            FalloutNifVector3[] t = [bad, new(1, 0, 0), bad];
            FalloutNifVector3[] b = [new(0, flip, 0), bad, bad];
            var restored = FalloutNifFile.RecoverBasis(points, normal, t, b,
                [[new(0, 0), new(1, 0), new(0, flip)]], good.Triangles);
            if (restored.Length != 3 || !float.IsNaN(restored[0].Tangent.X) ||
                t.Any(v => v != new FalloutNifVector3(1, 0, 0)) || b.Any(v => v != new FalloutNifVector3(0, flip, 0)))
                throw new InvalidDataException("A mirrored or damaged tangent frame lost its surface orientation.");
            // Only U varies over the first island and only V over the second.
            // The stored perpendicular direction fixes the handedness.
            t[0] = bad;
            FalloutNifFile.RecoverBasis(points, normal, t, b, [[new(.2f, 1), new(.9f, 1), new(.2f, 1)]], good.Triangles);
            if (t[0] != new FalloutNifVector3(1, 0, 0))
                throw new InvalidDataException("The U gradient did not recover a damaged tangent.");
            b[0] = bad;
            FalloutNifFile.RecoverBasis(points, normal, t, b, [[new(2, 0), new(2, 0), new(2, flip)]], good.Triangles);
            if (b[0] != new FalloutNifVector3(0, flip, 0))
                throw new InvalidDataException("The V gradient did not recover a damaged bitangent.");
            t[0] = bad;
            b[0] = bad;
            try
            {
                FalloutNifFile.RecoverBasis(points, normal, t, b, [[new(0, 0), new(1, 0), new(0, 0)]], good.Triangles);
                throw new InvalidOperationException("One UV direction cannot determine both surface vectors.");
            }
            catch (InvalidDataException) { }
            b[0] = new(0, flip, 0);
            t[0] = bad;
            try
            {
                FalloutNifFile.RecoverBasis(points, normal, t, b, [[default, default, default]], good.Triangles);
                throw new InvalidOperationException("An unsupported basis was accepted without a UV direction.");
            }
            catch (InvalidDataException) { }
        }
        var second = new Counts();
        Inspect(good with
        {
            Radius = .5f,
            Triangles = [new(1, 0, 2), new(0, 1, 0), new(0, 1, 3)],
            TextureCoordinates = [[new(float.NaN, 0), new(0, 0), new(1, 1)]]
        }, second);
        if (second.Reversed != 1 || second.Degenerates != 1 || second.Invalid != 2 || second.Outside != 2)
            throw new InvalidDataException("Faults escaped the mesh audit.");
    }
}
