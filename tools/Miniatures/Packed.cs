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

    private sealed record Finish(string Diffuse, Vector2 Offset, Vector2 Scale, bool TwoSided,
        bool Cutout, float Threshold, bool Blend, float Opacity, bool Write, bool Test, bool Decal);

    internal static string Material(Archives archive, string name) => ReadFinish(archive, name).Diffuse;

    private static Finish ReadFinish(Archives archive, string name)
    {
        var bytes = archive.Read(Archives.Key("materials", name));
        if (bytes.Length < 67 || !bytes.AsSpan(0, 4).SequenceEqual("BGSM"u8) || BitConverter.ToInt32(bytes, 4) != 2)
            throw new InvalidDataException("Unsupported BGSM layout");
        float Value(int index) => BitConverter.ToSingle(bytes, index);
        using var reader = new BinaryReader(new MemoryStream(bytes));
        reader.BaseStream.Position = 63;
        return new(Text(reader), new(Value(12), Value(16)), new(Value(20), Value(24)),
            bytes[48] != 0, bytes[42] != 0, bytes[41] / 255f, bytes[32] != 0, Value(28), bytes[43] != 0, bytes[44] != 0, bytes[47] != 0);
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
        string Texture(int shader, out Finish? finish)
        {
            finish = null;
            if (shader < 0 || types[shader] != "BSLightingShaderProperty") return "";
            r.BaseStream.Position = offsets[shader] + 4;
            int name = r.ReadInt32();
            if (name >= 0 && strings[name].EndsWith(".bgsm", StringComparison.OrdinalIgnoreCase))
                return (finish = ReadFinish(archive, strings[name])).Diffuse;
            Links();
            r.BaseStream.Position += 28;
            int set = r.ReadInt32();
            if (set < 0 || types[set] != "BSShaderTextureSet") return "";
            r.BaseStream.Position = offsets[set];
            return r.ReadInt32() > 0 ? Text(r) : "";
        }
        var seen = new HashSet<int>();
        void Visit(int i, Transform3D parent)
        {
            if (i < 0 || !seen.Add(i)) return;
            string type = types[i];
            bool node = type.EndsWith("Node");
            if (!node && type is not ("BSTriShape" or "BSSubIndexTriShape" or "BSMeshLODTriShape" or "BSLODTriShape" or "BSDynamicTriShape")) return;
            r.BaseStream.Position = offsets[i] + 4;
            Links();
            r.ReadInt32();
            if ((r.ReadUInt32() & 1) != 0) return;
            var pose = parent * Transform(r);
            r.ReadInt32();
            if (node)
            {
                foreach (int child in Links()) Visit(child, pose);
                return;
            }
            r.BaseStream.Position += 20;
            int shader = r.ReadInt32(), alpha = r.ReadInt32();
            ulong layout = r.ReadUInt64();
            int stride = (int)(layout & 15) * 4;
            int triangles = stream == 100 ? r.ReadUInt16() : r.ReadInt32();
            int vertices = r.ReadUInt16(), size = r.ReadInt32();
            if (size == 0) return;
            if (stride < 8 || triangles <= 0 || checked(vertices * stride + triangles * 6) != size ||
                r.BaseStream.Position + size > offsets[i] + sizes[i]) throw new InvalidDataException("Packed size");
            var points = new Vector3[vertices];
            var uv = new Vector2[vertices];
            int rgba = (int)(layout >> 24 & 15) * 4;
            var colors = (layout & (1UL << 49)) != 0 ? new Color[vertices] : null;
            if (colors != null && (rgba == 0 || rgba + 4 > stride)) throw new InvalidDataException("Vertex RGBA offset");
            int uvOffset = (int)((layout >> 8) & 15) * 4;
            for (int k = 0; k < vertices; k++)
            {
                long start = r.BaseStream.Position;
                points[k] = stream == 100 || (layout & (1UL << 54)) != 0 ? Vec(r)
                    : new((float)r.ReadHalf(), (float)r.ReadHalf(), (float)r.ReadHalf());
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

            if (type == "BSMeshLODTriShape")
            {
                int a = r.ReadInt32(), b = r.ReadInt32(), c = r.ReadInt32();
                if (a < 0 || b < 0 || c < 0 || a + (long)b + c != triangles)
                    throw new InvalidDataException("Invalid mesh LOD triangle ranges");
                // These ranges are cumulative detail. The close mesh includes all three.
            }
            var tex = Texture(shader, out var finish);
            Surface(pose, points, uv, indices, tex, alpha >= 0, colors, finish);
        }
        foreach (int root in roots) Visit(root, Transform3D.Identity);
        if (mesh.GetSurfaceCount() == 0) throw new InvalidDataException(string.Join("/", types.Distinct().Take(7)));
    }

    private void Oblivion(byte[] b)
    {
        using var r = new BinaryReader(new MemoryStream(b));
        while (r.ReadByte() != 10) { }
        uint v = r.ReadUInt32();
        if (v >= 0x14000004) r.ReadByte();
        int user = r.ReadInt32(), count = r.ReadInt32(), stream = r.ReadInt32();
        if (count is < 1 or > 65535 || user is not (10 or 11) || stream is not (6 or 9 or 11))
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
                int nextBlock = i;
                while (nextBlock < count && types[nextBlock] is "NiTriStripsData" or "NiTriShapeData" &&
                    !shapes.ContainsKey(nextBlock)) nextBlock++;
                if (nextBlock < count && types[nextBlock].StartsWith("bhk"))
                {
                    // Collision volumes are not render geometry. Only resume at
                    // an unambiguous link back to the owning scene node.
                    int end = Array.IndexOf(types, "bhkCollisionObject", i);
                    if (end <= 0 || !collision.TryGetValue(end, out var owner)) throw new InvalidDataException("Collision owner");
                    int match = -1;
                    for (int at = (int)r.BaseStream.Position; at <= b.Length - 10; at++)
                    {
                        if (BitConverter.ToInt32(b, at) != owner || BitConverter.ToInt32(b, at + 6) != end - 1 ||
                            !types[end - 1].StartsWith("bhkRigidBody")) continue;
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
                    int sets = r.ReadByte(), flags = r.ReadByte();
                    if (r.ReadBoolean()) Skip(n * ((flags & 16) == 0 ? 12 : 36));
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
                        Surface(shape.Pose, points, uv, indices.ToArray(), path, shape.Props.Any(p => types[p] == "NiAlphaProperty"));
                    }
                    continue;
                }
                Text(r);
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
