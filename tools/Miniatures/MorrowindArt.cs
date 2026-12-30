using Godot;
using System.Text;

// Read the classic archive directory once. All offsets are relative to the
// end of its hash table. No archive member is written to disk.
internal sealed class MorrowindArt : IDisposable
{
    private readonly List<BinaryReader> archives = [];
    private readonly Dictionary<string, (BinaryReader Source, long Offset, int Length)> files = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, Texture2D?> textures = new(StringComparer.OrdinalIgnoreCase);
    public int MissingTextures;
    internal readonly List<IslandSurface> Surfaces = [];

    public MorrowindArt(IEnumerable<string> masters)
    {
        try { foreach (string master in masters) Add(Path.ChangeExtension(master, ".bsa")); }
        catch { Dispose(); throw; }
    }

    private void Add(string path)
    {
        var archive = new BinaryReader(File.OpenRead(path));
        archives.Add(archive);
        if (archive.ReadUInt32() != 256) throw new InvalidDataException(path);
        long hashes = 12L + archive.ReadUInt32();
        int count = archive.ReadInt32();
        if (count < 0 || count > 1000000 || hashes + count * 8 > archive.BaseStream.Length)
            throw new InvalidDataException(path);
        var entries = new (long, int)[count];
        for (int i = 0; i < count; i++)
        {
            int length = archive.ReadInt32();
            entries[i] = (hashes + count * 8 + archive.ReadUInt32(), length);
        }
        var names = archive.ReadBytes(checked((int)(hashes - 12 - count * 8)));
        for (int i = 0; i < count; i++)
        {
            int index = count * 4 + BitConverter.ToInt32(names, i * 4);
            files[Encoding.Latin1.GetString(names, index, Array.IndexOf(names, (byte)0, index) - index)] = (archive, entries[i].Item1, entries[i].Item2);
        }
    }

    public void Dispose() { foreach (var archive in archives) archive.Dispose(); }

    private byte[] Read(string key)
    {
        var (archive, start, length) = files[key];
        if (length is < 1 or > 64000000 || start + length > archive.BaseStream.Length)
            throw new InvalidDataException(key);
        archive.BaseStream.Position = start;
        return archive.ReadBytes(length);
    }

    public Texture2D? Texture(string path)
    {
        string key = @"textures\" + Path.GetFileNameWithoutExtension(path) + ".dds";
        if (textures.TryGetValue(key, out var cached)) return cached;
        if (files.ContainsKey(key))
        {
            var image = new Image();
            // Classic DDS chains often end at a single compression block.
            // Read level zero, then regenerate the complete mip chain in memory.
            var bytes = Read(key);
            BitConverter.TryWriteBytes(bytes.AsSpan(28), 1);
            if (image.LoadDdsFromBuffer(bytes) == Error.Ok && !image.IsEmpty())
            {
                if (image.IsCompressed()) image.Decompress();
                image.GenerateMipmaps();
                return textures[key] = ImageTexture.CreateFromImage(image);
            }
        }
        GD.Print($"Missing {path} candidates {string.Join(',', files.Keys.Where(k => k.Contains("default", StringComparison.OrdinalIgnoreCase)))}");
        MissingTextures++;
        return textures[key] = null;
    }

    internal sealed class Block
    {
        public Transform3D Local = Transform3D.Identity;
        public int[] Children = [], Properties = [];
        public int Data = -1, Source = -1;
        public string File = "", Name = "", Kind = "";
        public int Controller = -1, Skin = -1, Extra = -1;
        public List<(Transform3D Bind, (ushort Vertex, float Weight)[] Weights)>? Bones;
        public List<(float Time, string Key)>? Events;
        public IslandTrack? Track;
        public bool Hidden, Alpha;
        public ushort AlphaFlags;
        public byte Threshold;
        public Color? Diffuse, Glow;
        public IslandSurface.Control? Motion;
        public IslandSurface.Key[][]? UVKeys;
        public Vector3[] Points = [], Normals = [];
        public Vector2[] UV = [];
        public int[] Indices = [];
    }

    private readonly Dictionary<string, (Block[] Blocks, int[] Roots)> bodyFiles = new(StringComparer.OrdinalIgnoreCase);
    internal (Block[] Blocks, int[] Roots) BodyFile(string name)
    {
        if (!bodyFiles.TryGetValue(name, out var file)) bodyFiles.Add(name, file = Parse(name));
        return file;
    }

    internal (Block[] Blocks, int[] Roots) Parse(string model)
    {
        using var r = new BinaryReader(new MemoryStream(Read(@"meshes\" + model)));
        int Int() => r.ReadInt32();
        void Skip(int n)
        {
            if (n < 0 || n > r.BaseStream.Length - r.BaseStream.Position) throw new InvalidDataException("Block overrun");
            r.BaseStream.Position += n;
        }
        string Str()
        {
            int n = Int();
            if (n is < 0 or > 4096) throw new InvalidDataException($"String at {r.BaseStream.Position}");
            return Encoding.Latin1.GetString(r.ReadBytes(n));
        }
        int[] Links()
        {
            int n = Int();
            if (n is < 0 or > 65535) throw new InvalidDataException("Link count");
            return Enumerable.Range(0, n).Select(_ => Int()).ToArray();
        }
        Vector3 Vec() => new(r.ReadSingle(), r.ReadSingle(), r.ReadSingle());
        while (r.ReadByte() != 10) { }
        if (Int() != 0x04000002) throw new InvalidDataException("NIF version");
        int count = Int();
        if (count is < 1 or > 65535) throw new InvalidDataException("Block count");
        var blocks = new Block[count];
        for (int i = 0; i < count; i++)
        {
            string type = Str();
            var b = blocks[i] = new() { Kind = type };
            if (type == "NiTriShapeData")
            {
                int n = r.ReadUInt16();
                if (Int() == 0) throw new InvalidDataException("Absent vertices");
                b.Points = Enumerable.Range(0, n).Select(_ => Vec()).ToArray();
                if (Int() != 0) b.Normals = Enumerable.Range(0, n).Select(_ => Vec()).ToArray();
                Skip(16);
                if (Int() != 0) Skip(n * 16);
                int sets = r.ReadUInt16() & 63;
                if (Int() != 0 && sets > 0)
                {
                    b.UV = Enumerable.Range(0, n).Select(_ => new Vector2(r.ReadSingle(), r.ReadSingle())).ToArray();
                    Skip((sets - 1) * n * 8);
                }
                int indices = r.ReadUInt16() * 3;
                if (Int() != indices) throw new InvalidDataException("Triangle count");
                b.Indices = Enumerable.Range(0, indices).Select(_ => (int)r.ReadUInt16()).ToArray();
                int groups = r.ReadUInt16();
                for (int j = 0; j < groups; j++) Skip(2 * r.ReadUInt16());
                continue;
            }
            if (type == "NiStringExtraData") { b.Extra = Int(); Skip(4); b.Name = Str(); continue; }
            if (type == "NiVertWeightsExtraData") { Skip(8); Skip(4 * r.ReadUInt16()); continue; }
            // The atlas shows the stored bind pose, without advancing animation.
            if (type == "NiSkinInstance") { b.Data = Int(); Skip(4); b.Children = Links(); continue; }
            if (type == "NiSkinData")
            {
                Skip(52);
                int bones = Int();
                b.Bones = [];
                Skip(4);
                for (int bone = 0; bone < bones; bone++)
                {
                    var rotation = new Basis(Vec(), Vec(), Vec()).Transposed();
                    var translation = Vec();
                    var bind = new Transform3D(rotation.Scaled(Vector3.One * r.ReadSingle()), translation);
                    Skip(16);
                    var weights = new (ushort, float)[r.ReadUInt16()];
                    for (int w = 0; w < weights.Length; w++) weights[w] = (r.ReadUInt16(), r.ReadSingle());
                    b.Bones.Add((bind, weights));
                }
                continue;
            }
            if (type == "NiTextKeyExtraData")
            {
                Skip(8);
                int keys = Int();
                b.Events = [];
                for (int k = 0; k < keys; k++) b.Events.Add((r.ReadSingle(), Str()));
                continue;
            }
            if (type == "NiUVController") { b.Motion = IslandSurface.Control.Read(r); b.Data = Int(); continue; }
            if (type == "NiUVData") { b.UVKeys = IslandSurface.Read(r); continue; }
            if (type == "NiKeyframeController") { Skip(26); b.Data = Int(); continue; }
            if (type == "NiKeyframeData")
            {
                b.Track = new IslandTrack(r);
                continue;
            }
            if (type == "NiGeomMorpherController") { Skip(31); continue; }
            if (type == "NiMorphData")
            {
                int morphs = Int(), vertices = Int();
                Skip(1);
                for (int m = 0; m < morphs; m++)
                {
                    int n = Int(), mode = Int();
                    Skip(checked(n * (mode == 2 ? 16 : mode == 3 ? 20 : 8) + 12 * vertices));
                }
                continue;
            }
            if (type.EndsWith("Controller") || type.EndsWith("Data")) throw new InvalidDataException(type);
            b.Name = Str();
            b.Extra = Int();
            b.Controller = Int();
            switch (type)
            {
                case "NiNode":
                case "RootCollisionNode":
                case "NiTriShape":
                case "NiBSAnimationNode":
                case "NiBSParticleNode":
                    b.Hidden = (r.ReadUInt16() & 1) != 0 || type == "RootCollisionNode";
                    Vector3 origin = Vec();
                    var basis = new Basis(Vec(), Vec(), Vec()).Transposed();
                    b.Local = new(basis.Scaled(Vector3.One * r.ReadSingle()), origin);
                    Skip(12);
                    b.Properties = Links();
                    if (Int() != 0)
                    {
                        if (Int() != 1) throw new InvalidDataException("Bounding volume");
                        Skip(60);
                    }
                    if (type == "NiTriShape") { b.Data = Int(); b.Skin = Int(); }
                    else { b.Children = Links(); Links(); }
                    break;
                case "NiTexturingProperty":
                    Skip(6);
                    int slots = Int();
                    if (slots is < 0 or > 16) throw new InvalidDataException("Texture slots");
                    for (int j = 0; j < slots; j++)
                    {
                        if (Int() == 0) continue;
                        int source = Int();
                        if (j == 0) b.Source = source;
                        Skip(j == 5 ? 42 : 18);
                    }
                    break;
                case "NiSourceTexture":
                    if (r.ReadByte() != 1) throw new InvalidDataException("Embedded image");
                    b.File = Str();
                    Skip(13);
                    break;
                case "NiMaterialProperty":
                    Skip(14);
                    var color = Vec();
                    Skip(12);
                    var emission = Vec();
                    Skip(4);
                    b.Diffuse = new Color(color.X, color.Y, color.Z, r.ReadSingle());
                    b.Glow = new Color(emission.X, emission.Y, emission.Z);
                    break;
                case "NiAlphaProperty":
                    b.AlphaFlags = r.ReadUInt16(); b.Threshold = r.ReadByte();
                    b.Alpha = (b.AlphaFlags & 513) != 0;
                    break;
                case "NiShadeProperty":
                    if (r.ReadUInt16() != 1) throw new NotSupportedException("Flat vertex shading");
                    break;
                case "NiVertexColorProperty": Skip(10); break;
                case "NiZBufferProperty":
                case "NiSpecularProperty":
                case "NiWireframeProperty":
                case "NiDitherProperty": Skip(2); break;
                default: throw new InvalidDataException(type);
            }
        }
        return (blocks, Links());
    }

    public ArrayMesh Load(string model)
    {
        var (blocks, roots) = Parse(model);
        var mesh = new ArrayMesh();
        var seen = new HashSet<int>();
        void Visit(int index, Transform3D parent, int source = -1, Block? alpha = null, Block? paint = null)
        {
            if (index == -1) return;
            if (!seen.Add(index) || seen.Count > 4096) throw new InvalidDataException("Invalid node tree");
            var b = blocks[index];
            if (b.Hidden) return;
            if (b.Extra >= 0 && blocks[b.Extra].Name.TrimEnd('\0') == "MRK") return;
            foreach (int prop in b.Properties)
            {
                var value = blocks[prop];
                if (value.Source >= 0) source = value.Source;
                if (value.Alpha) alpha = value;
                if (value.Diffuse != null) paint = value;
            }
            var transform = parent * b.Local;
            foreach (int child in b.Children) Visit(child, transform, source, alpha, paint);
            if (b.Data < 0) return;
            var d = blocks[b.Data];
            var material = new StandardMaterial3D
            {
                CullMode = BaseMaterial3D.CullModeEnum.Disabled,
                TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic
            };
            if (source >= 0) material.AlbedoTexture = Texture(blocks[source].File);
            if (alpha != null)
            {
                if ((alpha.AlphaFlags & 512) != 0)
                {
                    material.Transparency = BaseMaterial3D.TransparencyEnum.AlphaScissor;
                    material.AlphaScissorThreshold = alpha.Threshold / 255f;
                }
                else material.Transparency = BaseMaterial3D.TransparencyEnum.AlphaDepthPrePass;
            }
            if (paint?.Diffuse is { } tint)
                material.AlbedoColor = material.AlbedoTexture == null ? tint : new Color(1, 1, 1, tint.A);
            if (b.Controller >= 0 && blocks[b.Controller].Motion is { } motion && (motion.Flags & 8) != 0)
            {
                if (blocks[blocks[b.Controller].Data].UVKeys is not { } keys) throw new InvalidDataException("UV motion data");
                Surfaces.Add(new(material, motion, keys));
                if (paint?.Glow is { } glow && (glow.R > 0 || glow.G > 0 || glow.B > 0))
                {
                    material.EmissionEnabled = true;
                    material.Emission = glow;
                    material.EmissionTexture = material.AlbedoTexture;
                    material.EmissionOperator = BaseMaterial3D.EmissionOperatorEnum.Multiply;
                }
            }
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = d.Points.Select(p => transform * p).ToArray();
            if (d.Normals.Length > 0) arrays[(int)Mesh.ArrayType.Normal] = d.Normals.Select(n => (transform.Basis * n).Normalized()).ToArray();
            if (d.UV.Length > 0) arrays[(int)Mesh.ArrayType.TexUV] = d.UV;
            if (d.Indices.Any(k => k >= d.Points.Length)) throw new InvalidDataException("Vertex index");
            arrays[(int)Mesh.ArrayType.Index] = d.Indices.Reverse().ToArray();
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, material);
        }
        foreach (int root in roots) Visit(root, Transform3D.Identity);
        if (mesh.GetSurfaceCount() == 0) throw new InvalidDataException("No visible shapes");
        return mesh;
    }
}
