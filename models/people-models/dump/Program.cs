// Private preview only: writes an owned person, as the engine would put them together, into the ignored local folder.
using System.Text.Json;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Formats.Gamebryo;
var outDir = args[1]; Directory.CreateDirectory(outDir);
using var source = RuntimeLiveContentSource.Open(args[0], RuntimeLiveContentSource.FalloutNewVegasGame, activePlugins: RuntimeLiveContentSource.ResolveVanillaPlugins(args[0]), includeImplicitPlugins: false);
using var records = FalloutPluginStack.Load(source.PluginSources);
object T(FalloutNifTransform t) => new { t = new[] { t.Translation.X, t.Translation.Y, t.Translation.Z }, r = t.RotationRowMajor, s = t.Scale };
void Texture(string path)
{
    if (!path.StartsWith("textures", StringComparison.OrdinalIgnoreCase)) path = "textures/" + path;
    var file = Path.Combine(outDir, "tex", path.Replace('\\', '/').Replace('/', '_').ToLowerInvariant());
    if (File.Exists(file) || !source.TryRead(path, null, out var bytes, out _)) return;
    Directory.CreateDirectory(Path.GetDirectoryName(file)!); File.WriteAllBytes(file, bytes);
}
object[] Bones(byte[] nif)
{
    var file = FalloutNifFile.Read(nif); var rows = new List<object>();
    void Walk(int block, string? parent) { if (block < 0 || file.ReadObject(block) is not FalloutNifNode n) return; rows.Add(new { name = n.Name, parent, local = T(n.Transform) }); foreach (var c in n.Children) Walk(c, n.Name); }
    foreach (var root in file.Roots) Walk(root, null); return rows.ToArray();
}
object[] Shapes(FalloutNifFile file, FalloutNpcPreparedPart? part)
{
    var rows = new List<object>(); var parents = new Dictionary<int, FalloutNifNode>();
    foreach (var b in file.Blocks) { try { if (file.ReadObject(b.Index) is FalloutNifNode n) foreach (var c in n.Children) if (c >= 0) parents[c] = n; } catch { } }
    foreach (var b in file.Blocks.Where(b => b.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape"))
    {
        var g = file.ReadGeometry(b.Index); if (part?.SelectedShape is { } only && !g.Name.Equals(only, StringComparison.OrdinalIgnoreCase)) continue;
        var m = part is not null && part.Geometry.TryGetValue(b.Index, out var own) ? own : file.ReadMeshData(g.Data);
        var textures = new List<string>(); var skinned = false;
        foreach (var p in g.Properties.Where(p => p >= 0)) { try { if (file.ReadObject(p) is FalloutNifShaderProperty { TextureSet: >= 0 } s && file.ReadObject(s.TextureSet) is FalloutNifShaderTextureSet set) { textures.AddRange(set.Textures); skinned |= s.ShaderType == 14; } } catch { } }
        if (part?.Part.TexturePath is { } over && (skinned || part.Part.Role is not ("body" or "hand-left" or "hand-right"))) { if (textures.Count > 0) textures[0] = over; else textures.Add(over); }
        foreach (var alt in part?.Part.AlternateTextures ?? []) if (alt.ShapeName.Equals(g.Name, StringComparison.OrdinalIgnoreCase)) { if (alt.Textures.TryGetValue("TX00", out var a)) textures[0] = a; if (alt.Textures.TryGetValue("TX01", out var n)) textures[1] = n; }
        foreach (var t in textures.Where(t => t.Length > 0)) Texture(t);
        object? skin = null;
        if (g.SkinInstance >= 0 && file.ReadObject(g.SkinInstance) is FalloutNifSkinInstance i && file.ReadObject(i.Data) is FalloutNifSkinData d)
            skin = new { root = T(d.SkinTransform), bones = i.Bones.Select((bone, k) => new { name = ((FalloutNifNode)file.ReadObject(bone)).Name, bind = T(d.Bones[k].SkinTransform), v = d.Bones[k].VertexWeights.Select(w => (int)w.Vertex), w = d.Bones[k].VertexWeights.Select(w => w.Weight) }) };
        var chain = new List<object>(); chain.Add(T(g.Transform)); var at = b.Index; while (parents.TryGetValue(at, out var up)) { chain.Add(T(up.Transform)); at = up.Block.Index; }
        rows.Add(new { role = part?.Part.Role ?? "model", name = g.Name, skinned, parent = parents.TryGetValue(b.Index, out var holder) ? holder.Name : null, chain, textures, skin, partitions = g.SkinInstance >= 0 && file.ReadObject(g.SkinInstance) is FalloutNifSkinInstance q ? q.BodyPartitions.Select(x => (int)x.BodyPart) : null,
            v = m.Vertices.SelectMany(v => new[] { v.X, v.Y, v.Z }), n = m.Normals.SelectMany(v => new[] { v.X, v.Y, v.Z }), uv = m.TextureCoordinates.Length == 0 ? [] : m.TextureCoordinates[0].SelectMany(v => new[] { v.U, v.V }), f = m.Triangles.SelectMany(t => new int[] { t.A, t.B, t.C }) });
    }
    return rows.ToArray();
}
void Save(string name, object value) { File.WriteAllText(Path.Combine(outDir, name + ".json"), JsonSerializer.Serialize(value)); Console.WriteLine(name); }
foreach (var job in args[2..])
{
    var a = job.Split('|');
    if (a[0] == "person") // person|name|hexface|armor,armor
    {
        var armor = a[3].Length == 0 ? [] : a[3].Split(',').Select(n => FalloutDialogueTopic.Find(records, "ARMO", n).FormKey).ToArray();
        var look = FalloutNpcAppearanceResolver.Resolve(records, new("FalloutNV.esm", Convert.ToUInt32(a[2], 16)), equippedArmor: armor);
        var made = FalloutNpcPreparedGeometry.Read(look, source);
        Save(a[1], new { female = look.Female, height = look.Height, skeleton = look.SkeletonPath, bones = Bones(made.Skeleton), hair = look.HairColorBytes.Select(x => (int)x), shapes = made.Parts.SelectMany(p => Shapes(p.Model, p)) });
    }
    else if (a[0] == "model") { source.TryRead(a[2], null, out var bytes, out _); var file = FalloutNifFile.Read(bytes); Save(a[1], new { bones = Bones(bytes), shapes = Shapes(file, null) }); }
    else if (a[0] == "pose") // pose|name|kf|fraction
    {
        if (!source.TryRead(a[2], null, out var bytes, out _)) { Console.WriteLine("absent " + a[2]); continue; }
        var file = FalloutNifFile.Read(bytes); var seq = file.Roots.Select(file.ReadControllerSequence).First(); var time = seq.StartTime + (seq.StopTime - seq.StartTime) * float.Parse(a[3], System.Globalization.CultureInfo.InvariantCulture);
        Save(a[1], seq.ControlledBlocks.Where(l => l.ControllerType == "NiTransformController" && l.NodeName != seq.TargetName).Select(l => { var s = new FalloutNifAnimationSampler(file, l.Interpolator).Sample(time); return new { bone = l.NodeName, t = s.Translation is { } t ? new[] { t.X, t.Y, t.Z } : null, q = s.Rotation is { } r ? new[] { r.W, r.X, r.Y, r.Z } : null }; }));
    }
    else if (a[0] == "find") foreach (var path in source.ResourcePathsUnder(a[1]).Where(p => p.Contains(a[2], StringComparison.OrdinalIgnoreCase)).Take(200)) Console.WriteLine(path);
}
if (args[2..].Contains("bare"))
    foreach (var record in records.EffectiveRecords("ARMO"))
    {
        var id = FalloutDialogueTopic.Text(record.ReadSubrecords().First(r => r.Signature == "EDID").Data.Span);
        foreach (var sig in new[] { "MODL", "MOD3" })
        {
            var field = record.ReadSubrecords().FirstOrDefault(r => r.Signature == sig); if (field.Data.Length < 5) continue;
            var path = "meshes/" + System.Text.Encoding.ASCII.GetString(field.Data.Span).TrimEnd('\0').Replace('\\', '/'); if (!source.TryRead(path, null, out var bytes, out _)) continue;
            try
            {
                var file = FalloutNifFile.Read(bytes); var bands = new int[9]; var other = new List<string>();
                foreach (var b in file.Blocks.Where(b => b.TypeName is "NiTriShape" or "NiTriStrips" or "BSSegmentedTriShape"))
                {
                    var g = file.ReadGeometry(b.Index); var shader = g.Properties.Where(p => p >= 0).Select(p => { try { return file.ReadObject(p); } catch { return null!; } }).OfType<FalloutNifShaderProperty>().FirstOrDefault();
                    var set = shader is { TextureSet: >= 0 } ? file.ReadObject(shader.TextureSet) as FalloutNifShaderTextureSet : null;
                    if (shader?.ShaderType != 14 && set?.Textures[0].Contains("characters", StringComparison.OrdinalIgnoreCase) != true) { other.Add(g.Name); continue; }
                    if (set?.Textures[1].Contains("gore", StringComparison.OrdinalIgnoreCase) == true) continue;
                    foreach (var v in file.ReadMeshData(g.Data).Vertices) if (Math.Abs(v.X) < 13) bands[Math.Clamp((int)(v.Z / 12.5f), 0, 8)]++;
                }
                Console.WriteLine($"{id,-38} {sig} {string.Join(' ', bands.Select(n => $"{n,4}"))}  {path[7..]} | {string.Join(',', other)}");
            }
            catch (Exception e) { Console.WriteLine(id + " " + e.Message); }
        }
    }
