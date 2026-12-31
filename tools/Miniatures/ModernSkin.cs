extern alias Native;
using Native::OpenNV.Runtime.Formats.Gamebryo;
using Godot;

// A complete actor shares one set of animated joints. Per-surface inverse binds
// remain separate, including when a face is authored in head-relative space.
internal sealed class ModernSkin(HavokSkeleton rig)
{
    internal sealed record Geometry(Vector3[] Points, Vector2[] Uv, int[] Faces, Vector3[]? Normals);
    private readonly Dictionary<string, (int Bone, Transform3D Local)> links = new(StringComparer.OrdinalIgnoreCase);
    internal readonly Skin Skin = new();
    internal bool ReadingSkeleton = true;
    internal int[] Indices = [];
    internal float[] Weights = [];
    internal int Effects;
    internal Vector3? SkinColor;
    internal Color? HairColor;
    internal float? HairPalette;
    internal HashSet<string>? DamageParts;
    internal int DamageSkipped;
    internal Transform3D[] Initial = [];
    internal Vector3 Lowest = new(0, 0, float.PositiveInfinity);
    internal string? TintMap;
    internal bool Face;
    internal float Weight = 1;
    internal bool Low;
    internal readonly Queue<Geometry> Lighter = new();

    private static Vector3 Vec(BinaryReader r) => new(r.ReadSingle(), r.ReadSingle(), r.ReadSingle());
    private static Basis BasisOf(BinaryReader r) => new Basis(Vec(r), Vec(r), Vec(r)).Transposed();
    private static Transform3D Checked(Basis rotation, Vector3 p, float scale)
    {
        if (!rotation.IsFinite() || !p.IsFinite() || !float.IsFinite(scale) || scale <= 0 ||
            Math.Abs(rotation.Determinant() - 1) > .05f)
            throw new InvalidDataException("Invalid joint transform");
        return new(rotation.Scaled(Vector3.One * scale), p);
    }

    private static int Count(BinaryReader r, int limit)
    {
        uint n = r.ReadUInt32();
        return n <= limit ? (int)n : throw new InvalidDataException("Actor array exceeds block limit");
    }

    internal void ReadJoints(BinaryReader r, string[] types, long[] offsets, string[] names, int[] roots)
    {
        // Extra weighting nodes in the character NIF (especially Fallout 4) inherit
        // from an animated ancestor. Keep their chain of authored local offsets.
        var seen = new HashSet<int>();
        void Visit(int id, int bone, Transform3D local, int depth)
        {
            if (id < 0) return;
            if (depth > 256 || id >= types.Length || !seen.Add(id)) throw new InvalidDataException("Invalid skeleton hierarchy");
            if (!types[id].EndsWith("Node", StringComparison.Ordinal)) return;
            r.BaseStream.Position = offsets[id];
            int name = r.ReadInt32();
            int extra = Count(r, 65535);
            r.BaseStream.Position += 4L * extra + 8;
            var p = Vec(r);
            var pose = Checked(BasisOf(r), p, r.ReadSingle());
            if (name >= 0 && rig.Bones.TryGetValue(names[name], out int joint))
            {
                local = Transform3D.Identity;
                bone = joint;
            }
            else local *= pose;
            if (bone >= 0 && name >= 0 && names[name].Length > 0)
            {
                if (links.TryGetValue(names[name], out var previous) && previous != (bone, local))
                    throw new InvalidDataException($"Ambiguous joint {names[name]}");
                links[names[name]] = (bone, local);
            }
            r.ReadInt32();
            int count = Count(r, types.Length);
            var children = new int[count];
            for (int i = 0; i < count; ++i) children[i] = r.ReadInt32();
            foreach (int child in children) Visit(child, bone, local, depth + 1);
        }
        foreach (int id in roots) Visit(id, -1, Transform3D.Identity, 0);
        if (links.Count == 0) throw new InvalidDataException("No skeleton joints matched the animation rig");
        ReadingSkeleton = false;
    }

    internal void Paint(BinaryReader r, long offset, Archives archive, Vector2[] uv, ref Fallout4Material? material, out Color[]? tint)
    {
        r.BaseStream.Position = offset;
        int type = r.ReadInt32();
        tint = null;
        if (Face && type == 4 && TintMap != null)
        {
            // FaceTint is the colour layer. The face diffuse still supplies skin detail.
            // Decode the colour plane directly, even for a partial authored mip chain.
            using (var image = archive.SourceImage(TintMap))
            {
                if (image.IsCompressed() && image.Decompress() != Error.Ok)
                    throw new InvalidDataException("Unreadable face colour");
                int width = image.GetWidth(), height = image.GetHeight();
                if (width <= 0 || height <= 0) throw new InvalidDataException("Empty face colour");
                tint = new Color[uv.Length];
                for (int k = 0; k < uv.Length; ++k)
                {
                    var p = uv[k];
                    tint[k] = image.GetPixel(Math.Clamp((int)(p.X * width), 0, width - 1),
                        Math.Clamp((int)(p.Y * height), 0, height - 1));
                    tint[k].A = 1;
                }
            }
            return;
        }
        if (Face && HairPalette is { } row && material?.Palette.Length > 0 && type == 6)
            material = material with { PaletteRow = row };
        Color? color = type switch
        {
            5 when SkinColor is { } skin => new Color(skin.X, skin.Y, skin.Z),
            6 => HairColor,
            _ => null
        };
        if (color.HasValue) tint = Enumerable.Repeat(color.Value, Weights.Length / 4).ToArray();
    }

    internal Geometry Read(BinaryReader r, int skin, int stream, string[] types, long[] offsets, int[] sizes,
        string[] names, int shape, ulong layout, int triangles, int vertices, int size)
    {
        bool skyrim = stream == 100;
        long packed = r.BaseStream.Position, dynamic = -1;
        int stride = (int)(layout & 15) * 4;
        void Seek(int i, params string[] allowed)
        {
            if ((uint)i >= types.Length || !allowed.Contains(types[i])) throw new InvalidDataException("Invalid skin link");
            r.BaseStream.Position = offsets[i];
        }
        void Bounds(int i, long length)
        {
            if (length < 0 || r.BaseStream.Position + length > offsets[i] + sizes[i])
                throw new InvalidDataException($"Truncated {types[i]}");
        }
        Seek(skin, skyrim ? ["NiSkinInstance", "BSDismemberSkinInstance"] : ["BSSkin::Instance"]);
        int data = r.ReadInt32(), part = r.ReadInt32();
        if (skyrim) r.ReadInt32();
        else data = part;
        int count = Count(r, 1024);
        if (count == 0) throw new InvalidDataException("Skin without joints");
        var joints = new int[count];
        Bounds(skin, count * 4L);
        for (int n = 0; n < count; n++) joints[n] = r.ReadInt32();
        var bones = new (int Bone, Transform3D Local)[count];
        for (int n = 0; n < count; ++n)
        {
            Seek(joints[n], "NiNode", "BSFadeNode");
            int name = r.ReadInt32();
            if ((uint)name >= names.Length || !links.TryGetValue(names[name], out bones[n]))
                throw new InvalidDataException("Unbound skin joint " + ((uint)name < names.Length ? names[name] : "?"));
        }
        Seek(data, skyrim ? "NiSkinData" : "BSSkin::BoneData");
        if (skyrim) r.BaseStream.Position += 52;
        if (r.ReadInt32() != count) throw new InvalidDataException("Bone count mismatch");
        bool listed = skyrim && r.ReadBoolean();
        int first = Skin.GetBindCount();
        for (int n = 0; n < count; n++)
        {
            Bounds(data, skyrim ? 70 : 68);
            if (!skyrim) r.BaseStream.Position += 16;
            var inverse = Checked(BasisOf(r), Vec(r), r.ReadSingle());
            if (!Low) Skin.AddBind(bones[n].Bone, bones[n].Local * inverse);
            if (skyrim)
            {
                r.BaseStream.Position += 16;
                int nWeights = r.ReadUInt16();
                if (listed) r.BaseStream.Position += nWeights * 6L;
                Bounds(data, 0);
            }
        }
        int[] faces;
        if (skyrim)
        {
            if (size != 0) throw new InvalidDataException("Inline SSE skin");
            Seek(part, "NiSkinPartition");
            int blocks = Count(r, 4096);
            int bytes = Count(r, sizes[part]);
            stride = Count(r, 60);
            layout = r.ReadUInt64();
            if (stride == 0 || bytes % stride != 0 || stride != (int)(layout & 15) * 4 ||
                vertices != 0 && vertices != bytes / stride || bytes / stride > ushort.MaxValue)
                throw new InvalidDataException("Invalid SSE skin stride");
            vertices = bytes / stride;
            Bounds(part, bytes);
            long dynamicStart = packed;
            packed = r.BaseStream.Position;
            r.BaseStream.Position += bytes;
            List<int> all = [];
            for (int k = 0; k < blocks; ++k)
            {
                int v = r.ReadUInt16(), t = r.ReadUInt16(), b = r.ReadUInt16();
                if (v > vertices || r.ReadUInt16() != 0 || r.ReadUInt16() != 4)
                    throw new InvalidDataException("Unsupported vertex partition");
                r.BaseStream.Position += b * 2L;
                if (r.ReadBoolean()) r.BaseStream.Position += v * 2L;
                if (r.ReadBoolean()) r.BaseStream.Position += v * 16L;
                if (r.ReadBoolean()) r.BaseStream.Position += t * 6L;
                if (r.ReadBoolean()) r.BaseStream.Position += v * 4L;
                r.BaseStream.Position += 10;
                Bounds(part, t * 6L);
                // The final index buffer addresses the shared vertex array.
                for (int j = 0; j < t * 3; j++) all.Add(r.ReadUInt16());
            }
            if (r.BaseStream.Position != offsets[part] + sizes[part]) throw new InvalidDataException("Trailing partition data");
            faces = all.ToArray();
            if (types[shape] == "BSDynamicTriShape")
            {
                r.BaseStream.Position = dynamicStart;
                if (r.ReadInt32() != 0 || r.ReadInt32() != vertices * 16)
                    throw new InvalidDataException("Invalid dynamic head geometry");
                Bounds(shape, vertices * 16L);
                dynamic = r.BaseStream.Position;
            }
        }
        else
        {
            r.BaseStream.Position = packed;
            if (triangles <= 0 || size != vertices * stride + triangles * 6L) throw new InvalidDataException("Skinned triangle count");
            Bounds(shape, size);
            r.BaseStream.Position += vertices * stride;
            faces = new int[triangles * 3];
            for (int j = 0; j < faces.Length; ++j) faces[j] = r.ReadUInt16();
        }

        int uvAt = (int)(layout >> 8 & 15) * 4, normalAt = (int)(layout >> 16 & 15) * 4;
        int weightsAt = (int)(layout >> 28 & 15) * 4;
        if (vertices == 0 || (layout & (1UL << 50)) == 0 || weightsAt + 12 > stride ||
            uvAt + 4 > stride || normalAt + 4 > stride || (layout & (1UL << 45)) == 0)
            throw new InvalidDataException("Invalid actor vertex attributes");
        var positions = new Vector3[vertices];
        var uv = new Vector2[vertices];
        var normals = (layout & 1UL << 47) != 0 ? new Vector3[vertices] : null;
        Indices = new int[vertices * 4];
        Weights = new float[vertices * 4];
        float Signed() => r.ReadByte() * (2f / 255) - 1;
        for (int v = 0; v < vertices; ++v)
        {
            long start = packed + v * stride;
            r.BaseStream.Position = dynamic >= 0 ? dynamic + v * 16 : start;
            positions[v] = skyrim || (layout & (1UL << 54)) != 0
                ? Vec(r) : new((float)r.ReadHalf(), (float)r.ReadHalf(), (float)r.ReadHalf());
            r.BaseStream.Position = start + uvAt;
            uv[v] = new((float)r.ReadHalf(), (float)r.ReadHalf());
            if (normals != null)
            {
                r.BaseStream.Position = start + normalAt;
                normals[v] = new Vector3(Signed(), Signed(), Signed()).Normalized();
            }
            r.BaseStream.Position = start + weightsAt;
            float sum = 0;
            for (int k = v * 4; k < v * 4 + 4; ++k)
            {
                float value = Weights[k] = (float)r.ReadHalf();
                if (value < 0 || !float.IsFinite(value)) throw new InvalidDataException("Invalid skin weight");
                sum += value;
            }
            if (Math.Abs(sum - 1) > .025f) throw new InvalidDataException($"Invalid bone weights {sum}");
            for (int k = v * 4; k < v * 4 + 4; ++k)
            {
                int joint = r.ReadByte();
                if (Weights[k] > 0 && joint >= count) throw new InvalidDataException("Invalid skin palette");
                Indices[k] = first + (Weights[k] > 0 ? joint : 0);
                Weights[k] /= sum;
            }
        }
        if (Low) Lighter.Enqueue(new(positions, uv, faces, normals));
        else if (Lighter.TryDequeue(out var low))
        {
            if (low.Points.Length != vertices || !low.Faces.AsSpan().SequenceEqual(faces))
                throw new InvalidDataException("Weight variant topology differs");
            for (int v = 0; v < vertices; ++v)
            {
                positions[v] = low.Points[v].Lerp(positions[v], Weight);
                if (normals != null && low.Normals != null)
                    normals[v] = low.Normals[v].Lerp(normals[v], Weight).Normalized();
            }
        }
        if (!Low && !Face)
        {
            var transforms = new Transform3D[count];
            for (int k = 0; k < count; ++k)
                transforms[k] = Initial[bones[k].Bone] * Skin.GetBindPose(first + k);
            for (int v = 0; v < vertices; ++v)
            {
                Vector3 p = default;
                for (int k = 4 * v; k < 4 * v + 4; k++)
                    p += (transforms[Indices[k] - first] * positions[v]) * Weights[k];
                if (p.Z < Lowest.Z) Lowest = p;
            }
        }
        return new(positions, uv, faces, normals);
    }
}
