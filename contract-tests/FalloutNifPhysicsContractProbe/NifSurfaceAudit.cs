using System.Numerics;
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;

internal static class NifSurfaceAudit
{
    // Re-open the exact member, including archive name. The same relative
    // path can occur in several archives with different geometry.
    internal static int Run(string root, string findings)
    {
        var files = new Dictionary<string, List<string>>();
        foreach (var line in File.ReadLines(findings))
        {
            using var doc = JsonDocument.Parse(line);
            var row = doc.RootElement;
            if (!row.TryGetProperty("entry", out var counts) ||
                (counts.GetProperty("Errors").GetInt64() == 0 && counts.GetProperty("BrokenUv").GetInt64() == 0)) continue;
            var origin = row.GetProperty("origin").GetString()!;
            if (!files.TryGetValue(origin, out var members)) files.Add(origin, members = []);
            members.Add(row.GetProperty("name").GetString()!);
        }
        string Under(string relative)
        {
            var name = Path.GetFullPath(Path.Combine(root, relative));
            if (!Path.GetRelativePath(root, name).StartsWith("..", StringComparison.Ordinal) &&
                !Path.IsPathRooted(relative) && !Path.IsPathRooted(Path.GetRelativePath(root, name))) return name;
            throw new InvalidDataException("Outside the measured model root.");
        }
        foreach (var (origin, names) in files)
        {
            using var archive = origin == "loose" ? null : new FalloutBsaArchive(Under(origin));
            foreach (var name in names)
            {
                var model = FalloutNifFile.Read(archive?.Read(name) ?? File.ReadAllBytes(Under(name)));
                foreach (var block in model.Blocks)
                {
                    if (block.TypeName is not ("NiTriShapeData" or "NiTriStripsData")) continue;
                    var mesh = model.InspectStoredMesh(block.Index);
                    var faults = Inspect(mesh);
                    if (faults.Count == 0) continue;
                    var owners = model.Blocks.Where(b => b.TypeName is "NiTriShape" or "NiTriStrips" or "BSLODTriShape" or "BSSegmentedTriShape")
                        .Select(b => model.ReadObject(b.Index)).OfType<FalloutNifGeometry>().Where(g => g.Data == block.Index).ToArray();
                    var inputs = owners.Select(g => new
                    {
                        g.Name, g.Flags, g.Controller,
                        properties = g.Properties.Where(p => p >= 0).Select(p => model.Blocks[p].TypeName).ToArray(),
                        lighting = g.Properties.Where(p => p >= 0 && model.Blocks[p].TypeName == "BSShaderPPLightingProperty")
                            .Select(p => (FalloutNifShaderProperty)model.ReadObject(p)).Select(p => new
                            {
                                p.ShaderType, p.ShaderFlags, p.ShaderFlags2,
                                layers = p.TextureSet < 0 ? [] : ((FalloutNifShaderTextureSet)model.ReadObject(p.TextureSet))
                                    .Textures.Select(t => !string.IsNullOrWhiteSpace(t)).ToArray(),
                            }).ToArray(),
                    }).ToArray();
                    var drawable = true;
                    try { model.ReadMeshData(block.Index).PrimaryCoordinates(); }
                    catch (InvalidDataException) { drawable = false; }
                    Console.WriteLine(JsonSerializer.Serialize(new
                    {
                        name, origin, block.Index, count = mesh.Vertices.Length, mesh.DecodedUvSets, drawable, faults, inputs,
                    }));
                }
            }
        }
        return 0;
    }

    private static Dictionary<string, int> Inspect(FalloutNifMeshData mesh)
    {
        var results = new Dictionary<string, int>();
        static bool Bad(float x) => !float.IsFinite(x);
        static bool Broken(FalloutNifVector3 v) => Bad(v.X) || Bad(v.Y) || Bad(v.Z);
        static Vector3 V(FalloutNifVector3 v) => new(v.X, v.Y, v.Z);
        var tex = mesh.TextureCoordinates.FirstOrDefault();
        var p = mesh.Vertices;
        bool Missing(int i) => tex != null && (Bad(tex[i].U) || Bad(tex[i].V));
        bool T(int i) => mesh.Tangents.Length != 0 && Broken(mesh.Tangents[i]);
        bool B(int i) => mesh.Bitangents.Length != 0 && Broken(mesh.Bitangents[i]);
        bool Good(int i) => !T(i) && !B(i) && !Missing(i);
        var affected = Enumerable.Range(0, p.Length).Where(i => !Good(i)).ToArray();
        if (affected.Length == 0) return results;

        var neighbors = affected.ToDictionary(i => i, _ => new HashSet<int>());
        var referenced = new HashSet<int>();
        var nonzero = new HashSet<int>();
        var planar = new HashSet<int>();
        foreach (var (a, b, c) in mesh.Triangles)
        {
            var face = Vector3.Cross(V(p[b]) - V(p[a]), V(p[c]) - V(p[a]));
            var rank = 0;
            if (tex != null && !Missing(a) && !Missing(b) && !Missing(c))
            {
                Vector2 At(int i) => new(tex[i].U, tex[i].V);
                var u = At(b) - At(a);
                var v = At(c) - At(a);
                rank = u.X * v.Y - u.Y * v.X != 0 ? 2 : u != default || v != default ? 1 : 0;
            }
            void Touch(int i, int j, int k)
            {
                if (!neighbors.TryGetValue(i, out var list)) return;
                referenced.Add(i);
                if (face == Vector3.Zero) return;
                list.Add(j);
                list.Add(k);
                if (rank > 0) nonzero.Add(i);
                if (rank == 2) planar.Add(i);
            }
            Touch(a, b, c);
            Touch(b, a, c);
            Touch(c, a, b);
        }
        var atPoint = Enumerable.Range(0, p.Length).Where(Good).ToLookup(i => p[i]);
        foreach (var (i, adjacent) in neighbors)
        {
            var duplicate = atPoint[p[i]].Any(j => (mesh.Normals.Length == 0 || mesh.Normals[i] == mesh.Normals[j]) &&
                (tex == null || Missing(i) || tex[i] == tex[j]));
            var state = !referenced.Contains(i) ? "unused" : adjacent.Count == 0 ? "empty" : planar.Contains(i) ? "plane" :
                nonzero.Contains(i) ? "line" : "point";
            var key = (Missing(i) ? "uv" : "") + (T(i) ? "T" : "") + (B(i) ? "B" : "") + "/" + state +
                (duplicate ? "/same" : "") + (adjacent.Any(Good) ? "/near" : "");
            results[key] = results.GetValueOrDefault(key) + 1;
        }
        return results;
    }
}
