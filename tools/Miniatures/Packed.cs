extern alias Native;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using Godot;
using System.Text;

internal sealed partial class Scenery
{
    private static string Text(BinaryReader r)
    {
        int size = r.ReadInt32();
        if ((uint)size > 65536) throw new InvalidDataException("Invalid NIF string");
        return Encoding.Latin1.GetString(r.ReadBytes(size)).TrimEnd('\0');
    }

    private static Vector3 Vec(BinaryReader r) => new(r.ReadSingle(), r.ReadSingle(), r.ReadSingle());
    private static Transform3D Transform(BinaryReader r)
    {
        var p = Vec(r);
        var basis = new Basis(Vec(r), Vec(r), Vec(r)).Transposed();
        return new(basis.Scaled(Vector3.One * r.ReadSingle()), p);
    }

    private Fallout4Material? ReadFinish(string name)
    {
        var rule = paint.Resolve(variant, name);
        if (!archive.Contains(rule.Target) && !rule.Target.Equals(Archives.Key("materials", name), StringComparison.OrdinalIgnoreCase))
        {
            // A missing replacement cannot erase the remaining authored surfaces or their geometry.
            if (archive.MissingSwaps.Add(rule.Target))
                GD.Print($"Unresolved MSWP {variant.Swap:X8} {rule.Target}, retaining source material {name}");
            rule = new(Archives.Key("materials", name), variant.Color);
        }
        if (!archive.Contains(rule.Target))
        {
            GD.Print($"Unresolved BGSM {rule.Target} on {variant.Path}");
            return null;
        }
        var settings = archive.ReadMaterial(rule.Target);
        return rule.Color.HasValue ? settings with { PaletteRow = rule.Color.Value } : settings;
    }

    private void Modern(byte[] bytes)
    {
        using var r = new BinaryReader(new MemoryStream(bytes));
        while (r.ReadByte() != 10) { }
        if (r.ReadUInt32() != 0x14020007 || r.ReadByte() != 1 || r.ReadInt32() != 12)
            throw new InvalidDataException("NIF signature");
        int count = r.ReadInt32(), stream = r.ReadInt32();
        if (stream is not (100 or 130) || (uint)count > 65535) throw new InvalidDataException("NIF stream");
        for (int i = 0; i < (stream == 130 ? 4 : 3); i++) r.ReadBytes(r.ReadByte());
        var names = Enumerable.Range(0, r.ReadUInt16()).Select(_ => Text(r)).ToArray();
        var types = Enumerable.Range(0, count).Select(_ => names[r.ReadUInt16()]).ToArray();
        var sizes = Enumerable.Range(0, count).Select(_ => r.ReadInt32()).ToArray();
        int nstrings = r.ReadInt32();
        if ((uint)nstrings > 100000) throw new InvalidDataException("NIF string count");
        r.ReadInt32();
        var strings = Enumerable.Range(0, nstrings).Select(_ => Text(r)).ToArray();
        // Group lengths precede the blocks.
        int groups = r.ReadInt32();
        r.BaseStream.Position += checked(groups * 4);
        long[] offsets = new long[count];
        for (int i = 0; i < count; i++)
        {
            offsets[i] = r.BaseStream.Position;
            if (sizes[i] < 0) throw new InvalidDataException("NIF block size");
            r.BaseStream.Position += sizes[i];
        }
        int[] Links()
        {
            int n = r.ReadInt32();
            if ((uint)n > 65535) throw new InvalidDataException("NIF links");
            return Enumerable.Range(0, n).Select(_ => r.ReadInt32()).ToArray();
        }
        int[] roots = Links();
        if (Character is { ReadingSkeleton: true })
        {
            Character.ReadJoints(r, types, offsets, strings, roots);
            return;
        }
        string Texture(int shader, out Fallout4Material? finish, out string normal)
        {
            finish = null;
            normal = "";
            if (shader < 0 || types[shader] != "BSLightingShaderProperty") return "";
            r.BaseStream.Position = offsets[shader] + 4;
            int name = r.ReadInt32();
            if (name >= 0 && strings[name].EndsWith(".bgsm", StringComparison.OrdinalIgnoreCase))
            {
                finish = ReadFinish(strings[name]);
                if (finish != null)
                {
                    if (!finish.ModelSpaceNormals) normal = finish.Normal;
                    return finish.Diffuse;
                }
                // Use an embedded texture set only if this shader actually links one.
                archive.UnboundSurfaces++;
            }
            Links();
            r.BaseStream.Position += 4;
            uint flags = r.ReadUInt32();
            r.BaseStream.Position += 20;
            int set = r.ReadInt32();
            if (set < 0 || types[set] != "BSShaderTextureSet") return "";
            r.BaseStream.Position = offsets[set];
            int size = r.ReadInt32();
            string diffuse = size > 0 ? Text(r) : "";
            if (size > 1) normal = Text(r);
            if (stream == 130 && Character is { Face: true, HairPalette: { } row } && (flags & 16) != 0 && size >= 4)
            {
                // FaceGen can reference the gradient directly in texture slot 3
                // instead of a BGSM. The actor's colour form selects its row.
                Text(r);
                string gradient = Text(r);
                if (gradient.Length > 0)
                    finish = new Fallout4Material(diffuse, 0, 0, 1, 1, true, true, .5f, false, 1, true, true, false, gradient, row);
            }
            return diffuse;
        }
        var seen = new HashSet<int>();
        void Visit(int i, Transform3D parent)
        {
            if (i < 0 || !seen.Add(i)) return;
            string type = types[i];
            bool node = type.EndsWith("Node");
            if (!node && type is not ("BSTriShape" or "BSSubIndexTriShape" or "BSMeshLODTriShape" or "BSLODTriShape" or "BSDynamicTriShape")) return;
            r.BaseStream.Position = offsets[i] + 4;
            var extra = Links();
            if (block != null)
            {
                var restore = r.BaseStream.Position;
                foreach (int id in extra.Where(id => id >= 0 && types[id] == "NiIntegerExtraData"))
                {
                    r.BaseStream.Position = offsets[id];
                    if (strings[r.ReadInt32()] == "ToggleRefID" && !block.Enabled(r.ReadUInt32())) return;
                }
                r.BaseStream.Position = restore;
            }
            r.ReadInt32();
            if ((r.ReadUInt32() & 1) != 0) return;
            var pose = parent * Transform(r);
            r.ReadInt32();
            if (node)
            {
                foreach (int child in Links()) Visit(child, pose);
                return;
            }
            r.BaseStream.Position += 16;
            int skin = r.ReadInt32();
            int shader = r.ReadInt32(), alpha = r.ReadInt32();
            ulong layout = r.ReadUInt64();
            int stride = (int)(layout & 15) * 4;
            int triangles = stream == 100 ? r.ReadUInt16() : r.ReadInt32();
            int vertices = r.ReadUInt16(), size = r.ReadInt32();
            if (Character != null)
            {
                if (Character is { Face: true, DamageParts: { } damage })
                {
                    long start = r.BaseStream.Position;
                    r.BaseStream.Position = offsets[i];
                    int name = r.ReadInt32();
                    r.BaseStream.Position = start;
                    if (name >= 0 && damage.Contains(strings[name])) { Character.DamageSkipped++; return; }
                }
                if (skin < 0 || shader < 0) throw new InvalidDataException($"Unsupported actor geometry {type}");
                if (types[shader] == "BSEffectShaderProperty") { Character.Effects++; return; }
                var data = Character.Read(r, skin, stream, types, offsets, sizes, strings, i, layout, triangles, vertices, size);
                if (Character.Low) return;
                var texture = Texture(shader, out var settings, out _);
                if (string.IsNullOrWhiteSpace(texture)) throw new InvalidDataException("Missing actor material");
                Character.Paint(r, offsets[shader], archive, data.Uv, ref settings, out var tint);
                Surface(Transform3D.Identity, data.Points, data.Uv, data.Faces, texture, alpha >= 0, tint, settings, data.Normals);
                return;
            }
            if (size == 0) return;
            if (stride < 8 || triangles <= 0 || checked(vertices * stride + triangles * 6) != size ||
                r.BaseStream.Position + size > offsets[i] + sizes[i]) throw new InvalidDataException("Packed size");
            var points = new Vector3[vertices];
            var uv = new Vector2[vertices];
            int vertexStart = checked((int)r.BaseStream.Position);
            int normalOffset = (int)(layout >> 16 & 15) * 4, tangentOffset = (int)(layout >> 20 & 15) * 4;
            var normals = (layout & (1UL << 47)) != 0 ? new Vector3[vertices] : null;
            var tangents = normals != null && (layout & (1UL << 48)) != 0 ? new float[vertices * 4] : null;
            if (normals != null && (normalOffset == 0 || normalOffset + 4 > stride) ||
               tangents != null && (tangentOffset == 0 || tangentOffset + 4 > stride)) throw new InvalidDataException("Packed frame offset");
            float Signed() => r.ReadByte() * (2f / 255) - 1;
            int rgba = (int)(layout >> 24 & 15) * 4;
            var colors = (layout & (1UL << 49)) != 0 ? new Color[vertices] : null;
            if (colors != null && (rgba == 0 || rgba + 4 > stride)) throw new InvalidDataException("Vertex RGBA offset");
            int uvOffset = (int)((layout >> 8) & 15) * 4;
            for (int k = 0; k < vertices; k++)
            {
                long start = r.BaseStream.Position;
                points[k] = stream == 100 || (layout & (1UL << 54)) != 0 ? Vec(r)
                    : new((float)r.ReadHalf(), (float)r.ReadHalf(), (float)r.ReadHalf());
                float bx = 0;
                if (tangents != null) bx = stream == 100 || (layout & (1UL << 54)) != 0 ? r.ReadSingle() : (float)r.ReadHalf();
                if (normals != null)
                {
                    r.BaseStream.Position = start + normalOffset;
                    var n = normals[k] = new Vector3(Signed(), Signed(), Signed()).Normalized();
                    float by = Signed();
                    if (tangents != null)
                    {
                        r.BaseStream.Position = start + tangentOffset;
                        var t = new Vector3(Signed(), Signed(), Signed()).Normalized();
                        var bi = new Vector3(bx, by, Signed());
                        tangents[k * 4] = t.X; tangents[k * 4 + 1] = t.Y; tangents[k * 4 + 2] = t.Z;
                        tangents[k * 4 + 3] = n.Cross(t).Dot(bi) < 0 ? -1 : 1;
                    }
                }
                if (uvOffset > 0 && uvOffset + 4 <= stride)
                {
                    r.BaseStream.Position = start + uvOffset;
                    uv[k] = new((float)r.ReadHalf(), (float)r.ReadHalf());
                }
                if (colors != null)
                {
                    r.BaseStream.Position = start + rgba;
                    colors[k] = Color.Color8(r.ReadByte(), r.ReadByte(), r.ReadByte(), r.ReadByte());
                }
                r.BaseStream.Position = start + stride;
            }
            int[] indices = Enumerable.Range(0, triangles * 3).Select(_ => (int)r.ReadUInt16()).ToArray();

            var runs = block == null ? null : type == "BSSubIndexTriShape" ?
                FalloutDistantCells.Read(bytes.AsSpan((int)r.BaseStream.Position, checked((int)(offsets[i] + sizes[i] - r.BaseStream.Position))), stream, triangles) :
                throw new InvalidDataException($"Unsupported distant geometry {type}");
            bool ranges = false;
            if (type == "BSMeshLODTriShape")
            {
                int a = r.ReadInt32(), b = r.ReadInt32(), c = r.ReadInt32();
                if (a < 0 || b < 0 || c < 0 || a + (long)b + c != triangles)
                    throw new InvalidDataException("Invalid mesh LOD triangle ranges");
                ranges = (a > 0 ? 1 : 0) + (b > 0 ? 1 : 0) + (c > 0 ? 1 : 0) > 1;
            }
            var tex = Texture(shader, out var finish, out string normalMap);
            if (ranges && alpha < 0 && finish is not { Blend: true } && finish is not { Decal: true })
            {
                int before = indices.Length;
                indices = FalloutPackedTriangles.DistinctOpaque(bytes.AsMemory(vertexStart, vertices * stride), stride, indices);
                archive.MatchedDuplicates += (before - indices.Length) / 3;
            }
            Surface(pose, points, uv, indices, tex, alpha >= 0, colors, finish, normals, tangents, normalMap, runs);
        }
        foreach (int root in roots) Visit(root, Transform3D.Identity);
        if (mesh.GetSurfaceCount() == 0 && Character?.Low != true)
            throw new InvalidDataException(string.Join("/", types.Distinct().Take(7)));
    }

    internal void ReadCharacterRig(string path) => Modern(archive.Read(path));

    private void Oblivion(byte[] b)
    {
        using var r = new BinaryReader(new MemoryStream(b));
        while (r.ReadByte() != 10) { }
        uint v = r.ReadUInt32();
        if (v >= 0x14000004) r.ReadByte();
        int user = r.ReadInt32(), count = r.ReadInt32(), stream = r.ReadInt32();
        if (count is < 1 or > 65535 || user is not (10 or 11) ||
            stream is not (6 or 9 or 11) && !(user == 10 && stream == 8 && v == 0x0a020000))
            throw new InvalidDataException($"Oblivion header {user} {stream}");
        for (int k = 0; k < 3; k++) r.ReadBytes(r.ReadByte());
        var names = Enumerable.Range(0, r.ReadUInt16()).Select(_ => Text(r)).ToArray();
        var types = Enumerable.Range(0, count).Select(_ => names[r.ReadUInt16()]).ToArray();
        if (r.ReadInt32() != 0) throw new InvalidDataException("NIF groups");
        bool early = v == 0x0a020000;
        int Int() => r.ReadInt32();
        void Skip(int n)
        {
            if (n < 0 || n > b.Length - r.BaseStream.Position) throw new InvalidDataException("Extent");
            r.BaseStream.Position += n;
        }
        int[] Links()
        {
            int n = Int();
            if ((uint)n > count) throw new InvalidDataException("Links");
            return Enumerable.Range(0, n).Select(_ => Int()).ToArray();
        }
        Dictionary<int, Transform3D> parents = new() { [0] = Transform3D.Identity };
        Dictionary<int, (Transform3D Pose, int[] Props)> shapes = new();
        Dictionary<int, int> sources = new();
        Dictionary<int, string> textures = new();
        Dictionary<int, int> collision = new();
        int i = 0;
        try
        {
            for (; i < count; i++)
            {
                string type = types[i];
                if (type == "bhkCollisionObject")
                {
                    // A second node in a constrained pair can link to a body already read.
                    int target = Int();
                    Skip(2);
                    int linked = Int();
                    if (!collision.TryGetValue(i, out int node) || target != node || linked < 0 || linked >= i ||
                        types[linked] is not ("bhkRigidBody" or "bhkRigidBodyT"))
                        throw new InvalidDataException("Collision link");
                    continue;
                }
                int nextBlock = i;
                while (nextBlock < count && types[nextBlock] is "NiTriStripsData" or "NiTriShapeData" &&
                    !shapes.ContainsKey(nextBlock)) nextBlock++;
                if (nextBlock < count && types[nextBlock].StartsWith("bhk"))
                {
                    // Collision volumes are not render geometry. Only resume at
                    // an unambiguous link back to the owning scene node.
                    int end = Array.IndexOf(types, "bhkCollisionObject", i);
                    if (end <= 0 || !collision.TryGetValue(end, out var owner)) throw new InvalidDataException("Collision owner");
                    // A hinge may follow its rigid body. The collision object's Body link,
                    // not the immediately preceding block, identifies that body.
                    int match = -1;
                    for (int at = (int)r.BaseStream.Position; at <= b.Length - 10; at++)
                    {
                        if (BitConverter.ToInt32(b, at) != owner) continue;
                        int linked = BitConverter.ToInt32(b, at + 6);
                        if (linked < nextBlock || linked >= end || types[linked] is not ("bhkRigidBody" or "bhkRigidBodyT")) continue;
                        if (match >= 0) throw new InvalidDataException("Ambiguous collision");
                        match = at;
                    }
                    if (match < 0) throw new InvalidDataException("Unresolved collision");
                    r.BaseStream.Position = match + 10;
                    i = end;
                    continue;
                }
                if (type is "NiTriStripsData" or "NiTriShapeData")
                {
                    Skip(4);
                    int n = r.ReadUInt16();
                    Skip(2);
                    if (!r.ReadBoolean()) throw new InvalidDataException("No vertices");
                    var points = Enumerable.Range(0, n).Select(_ => Vec(r)).ToArray();
                    ushort flags = r.ReadUInt16();
                    // NiGeometryDataFlags stores the UV count in the low six bits.
                    // Bits 6..11 are a material number and do not add arrays to the stream.
                    int sets = flags & 0x3f;
                    Vector3[]? normals = null;
                    if (r.ReadBoolean())
                    {
                        normals = Enumerable.Range(0, n).Select(_ => Vec(r)).ToArray();
                        if ((flags & 0x1000) != 0) Skip(n * 24);
                    }
                    Skip(16);
                    if (r.ReadBoolean()) Skip(n * 16);
                    var uv = new Vector2[sets == 0 ? 0 : n];
                    for (int k = 0; k < uv.Length; k++) uv[k] = new(r.ReadSingle(), r.ReadSingle());
                    if (sets > 1) Skip((sets - 1) * n * 8);
                    Skip(early ? 2 : 6);
                    int faces = r.ReadUInt16();
                    List<int> indices = [];
                    if (type == "NiTriStripsData")
                    {
                        int[] lengths = Enumerable.Range(0, r.ReadUInt16()).Select(_ => (int)r.ReadUInt16()).ToArray();
                        if (!r.ReadBoolean()) throw new InvalidDataException("No strips");
                        foreach (int len in lengths)
                        {
                            int a = 0, middle = 0;
                            for (int k = 0; k < len; k++)
                            {
                                int last = r.ReadUInt16();
                                if (k >= 2 && a != last && a != middle && middle != last)
                                {
                                    indices.Add(k % 2 == 0 ? a : middle);
                                    indices.Add(k % 2 == 0 ? middle : a);
                                    indices.Add(last);
                                }
                                a = middle;
                                middle = last;
                            }
                        }
                    }
                    else
                    {
                        if (Int() != faces * 3 || !r.ReadBoolean()) throw new InvalidDataException("Triangle count");
                        for (int k = 0; k < faces * 3; k++) indices.Add(r.ReadUInt16());
                        int groups = r.ReadUInt16();
                        for (int k = 0; k < groups; k++) Skip(2 * r.ReadUInt16());
                    }
                    if (shapes.TryGetValue(i, out var shape))
                    {
                        string path = "";
                        foreach (int prop in shape.Props)
                            if (sources.TryGetValue(prop, out int source)) path = textures[source];
                        Surface(shape.Pose, points, uv, indices.ToArray(), path,
                            shape.Props.Any(p => types[p] == "NiAlphaProperty"), sourceNormals: normals);
                    }
                    continue;
                }
                if ((!early || type is "NiTransformController" or "NiTransformInterpolator" or "NiPathInterpolator" or
                        "NiPosData" or "NiFloatData" or "NiTransformData") && ReadControllerBlock(r, type))
                {
                    // This is the static scenery pass. The controller still needs an animation owner.
                    archive.SceneryControllerBlocks++;
                    continue;
                }
                Text(r);
                if (type == "BSFurnitureMarker") { Skip(checked(16 * Int())); continue; }
                if (type == "NiTextKeyExtraData")
                {
                    int keys = Int();
                    if ((uint)keys > (b.Length - r.BaseStream.Position) / 8) throw new InvalidDataException("Text key count");
                    for (int k = 0; k < keys; k++) { Skip(4); Text(r); }
                    continue;
                }
                if (type is "BSXFlags" or "NiIntegerExtraData") { Skip(4); continue; }
                if (type is "NiStringExtraData") { Text(r); continue; }
                if (type is "NiBinaryExtraData") { Skip(Int()); continue; }
                Links();
                Skip(4);
                switch (type)
                {
                    case "NiNode":
                    case "NiTriShape":
                    case "NiTriStrips":
                    case "BSFadeNode":
                        bool visible = (r.ReadUInt16() & 1) == 0;
                        var transform = Transform(r);
                        var props = Links();
                        int body = Int();
                        if (body >= 0) collision[body] = i;
                        bool active = parents.TryGetValue(i, out var parent) && visible;
                        if (type.EndsWith("Node"))
                        {
                            foreach (var child in Links()) if (active) parents[child] = parent * transform;
                            Links();
                        }
                        else
                        {
                            int data = Int();
                            Skip(4);
                            if (r.ReadBoolean()) { Text(r); Skip(4); }
                            if (active) shapes[data] = (parent * transform, props);
                        }
                        break;
                    case "NiMaterialProperty": Skip(56); break;
                    case "NiStencilProperty":
                        if (r.ReadBoolean()) throw new InvalidDataException("Active stencil test");
                        Skip(7 * sizeof(uint));
                        break;
                    case "NiAlphaProperty": Skip(3); break;
                    case "NiVertexColorProperty": Skip(10); break;
                    case "NiSpecularProperty":
                    case "NiWireframeProperty": Skip(2); break;
                    case "NiTexturingProperty":
                        Skip(4);
                        int slots = Int();
                        if ((uint)slots > 16) throw new InvalidDataException($"Slots {slots}");
                        for (int j = 0; j < slots; j++)
                        {
                            if (!r.ReadBoolean()) continue;
                            int source = Int();
                            if (j == 0) sources[i] = source;
                            Skip(early ? 16 : 12);
                            if (r.ReadBoolean()) Skip(28);
                            if (j == 5) Skip(24);
                        }
                        if (Int() != 0) throw new InvalidDataException("Shader slots");
                        break;
                    case "NiSourceTexture":
                        if (!r.ReadBoolean()) throw new InvalidDataException("Embedded");
                        textures[i] = Text(r);
                        Skip(18);
                        break;
                    default: throw new InvalidDataException(type);
                }
            }
            if (Int() != 1 || Int() != 0 || r.BaseStream.Position != b.Length) throw new InvalidDataException("Footer");
        }
        catch (Exception e) when (e is IOException or InvalidDataException)
        {
            throw new InvalidDataException($"{v:X} {i} {types[Math.Min(i, count - 1)]} {e.Message}", e);
        }
    }
}
