using Godot;
using System.Buffers.Binary;
using System.Text;

// Only the little-endian, eight-byte-pointer packfiles in the supported actor archives.
// Offsets always address the data payload. Pointer bytes in the disk image are not addresses.
internal sealed class HavokPack
{
    private readonly ReadOnlyMemory<byte> data;
    private readonly Dictionary<int, int> local = [], global = [];
    private readonly Dictionary<string, List<int>> types = new(StringComparer.Ordinal);
    internal readonly int Version;

    internal HavokPack(byte[] file)
    {
        if (file.Length < 64 || BitConverter.ToUInt64(file) != 0x10c0c01057e0e057ul ||
            file[16] != 8 || file[17] != 1 || BitConverter.ToInt32(file, 20) != 3)
            throw new InvalidDataException("Unsupported HKX platform or signature");
        Version = BitConverter.ToInt32(file, 12);
        int stride = Version switch { 8 => 48, 11 => 64, _ => throw new NotSupportedException($"HKX version {Version}") };
        int header = 64 + (Version == 11 ? BitConverter.ToUInt16(file, 62) : 0);
        if (header > file.Length - stride * 3) throw new InvalidDataException("Truncated HKX sections");
        int section = -1;
        ReadOnlyMemory<byte> names = default;
        for (int i = 0; i < 3; i++)
        {
            int start = header + stride * i;
            var name = Encoding.ASCII.GetString(file, start, 19).TrimEnd('\0');
            int At(int field) => BitConverter.ToInt32(file, start + 20 + field * 4);
            int origin = At(0), length = At(6);
            if (origin < header + 3 * stride || length < 0 || origin > file.Length - length)
                throw new InvalidDataException("Invalid HKX section range");
            for (int j = 1; j <= 5; ++j)
                if (At(j) < 0 || At(j) > At(j + 1)) throw new InvalidDataException("Out of order HKX sections");
            if (name == "__classnames__") names = file.AsMemory(origin, At(1));
            if (name != "__data__") continue;
            if (section >= 0 || names.IsEmpty || At(4) != length) throw new InvalidDataException("Unsupported HKX section layout");
            section = i;
            data = file.AsMemory(origin, At(1));
            for (int lane = 1; lane <= 3; lane++)
            {
                int width = lane == 1 ? 8 : 12;
                int end = origin + At(lane + 1);
                int cursor = origin + At(lane);
                while (cursor <= end - width)
                {
                    int key = BitConverter.ToInt32(file, cursor);
                    if (key == -1) break;
                    int owner = lane == 1 ? i : BitConverter.ToInt32(file, cursor + 4);
                    int target = BitConverter.ToInt32(file, cursor + width - 4);
                    if (key < 0 || key > data.Length - 8) throw new InvalidDataException("Invalid HKX pointer slot");
                    if (lane == 3)
                    {
                        if (owner != 0) throw new InvalidDataException("Invalid HKX type section");
                        string type = CString(names.Span, target);
                        if (!types.TryGetValue(type, out var rows)) types[type] = rows = [];
                        rows.Add(key);
                    }
                    else
                    {
                        var fixups = lane == 1 ? local : global;
                        if (owner != i || (uint)target > data.Length || !fixups.TryAdd(key, target))
                            throw new InvalidDataException("Unsupported HKX relocation");
                    }
                    cursor += width;
                }
                if (file.AsSpan(cursor, end - cursor).IndexOfAnyExcept((byte)0xff) >= 0)
                    throw new InvalidDataException("Invalid HKX fixup padding");
            }
        }
        if (section < 0 || data.IsEmpty) throw new InvalidDataException("Missing HKX data");
    }

    private static string CString(ReadOnlySpan<byte> block, int offset)
    {
        if ((uint)offset >= block.Length) throw new InvalidDataException("Invalid HKX string offset");
        int end = block[offset..].IndexOf((byte)0);
        if (end is < 0 or > 65535) throw new InvalidDataException("Unterminated HKX string");
        return Encoding.UTF8.GetString(block.Slice(offset, end));
    }

    internal ReadOnlySpan<byte> Read(int offset, int bytes)
    {
        if (offset < 0 || bytes < 0 || offset > data.Length - bytes) throw new InvalidDataException("HKX data range");
        return data.Span.Slice(offset, bytes);
    }

    internal int Int(int offset) => BinaryPrimitives.ReadInt32LittleEndian(Read(offset, 4));
    internal float Float(int offset) => BinaryPrimitives.ReadSingleLittleEndian(Read(offset, 4));
    internal Vector3 Point(int offset) => new(Float(offset), Float(offset + 4), Float(offset + 8));
    internal IReadOnlyList<int> Of(string type) => types.TryGetValue(type, out var rows) ? rows : [];
    internal int Single(string type) => Of(type) is [var entry] ? entry : throw new InvalidDataException($"Expected one {type}");
    internal int Target(int offset) => global.GetValueOrDefault(offset, -1);
    internal string Name(int offset) => CString(data.Span, local.GetValueOrDefault(offset, -1));

    internal int Array(int field, int count, int stride)
    {
        if (count < 0 || Int(field + 8) != count || (Int(field + 12) & 0x3fffffff) < count)
            throw new InvalidDataException("HKX array count");
        if (count == 0) return 0;
        int start = local.GetValueOrDefault(field, -1);
        Read(start, checked(count * stride));
        return start;
    }
}

internal sealed class HavokSkeleton
{
    internal readonly string Root;
    internal readonly string[] Names;
    internal readonly int[] Parents;
    internal readonly Transform3D[] Rest;
    internal readonly int Version;
    internal readonly Dictionary<string, int> Bones = new(StringComparer.OrdinalIgnoreCase);

    internal HavokSkeleton(HavokPack pack)
    {
        Version = pack.Version;
        // The first skeleton in hkaAnimationContainer is the animation rig. Others can be ragdolls.
        int container = pack.Single("hkaAnimationContainer");
        int rigs = pack.Int(container + 24);
        if (rigs <= 0) throw new InvalidDataException("No animation skeleton");
        int root = pack.Target(pack.Array(container + 16, rigs, 8));
        if (!pack.Of("hkaSkeleton").Contains(root)) throw new InvalidDataException("Missing animation skeleton");
        Root = pack.Name(root + 16);
        int count = pack.Int(root + 32);
        if (count is < 1 or > 4096) throw new InvalidDataException("Invalid skeleton size");
        int parents = pack.Array(root + 24, count, 2);
        int names = pack.Array(root + 40, count, 16);
        int poses = pack.Array(root + 56, count, 48);
        Names = new string[count];
        Parents = new int[count];
        Rest = new Transform3D[count];
        for (int i = 0; i < count; ++i)
        {
            Names[i] = pack.Name(names + i * 16);
            Parents[i] = BinaryPrimitives.ReadInt16LittleEndian(pack.Read(parents + i * 2, 2));
            if (Parents[i] < -1 || Parents[i] >= i || !Bones.TryAdd(Names[i], i))
                throw new InvalidDataException($"Ambiguous skeleton at {i}");
            int p = poses + i * 48;
            var rotation = new Quaternion(pack.Float(p + 16), pack.Float(p + 20), pack.Float(p + 24), pack.Float(p + 28));
            var scale = pack.Point(p + 32);
            if (Math.Abs(rotation.LengthSquared() - 1) > .005f || scale.X <= 0 || scale.Y <= 0 || scale.Z <= 0)
                throw new InvalidDataException($"Invalid bone transform at {i}");
            Rest[i] = new(new Basis(rotation.Normalized()) * Basis.FromScale(scale), pack.Point(p));
            if (!Rest[i].IsFinite()) throw new InvalidDataException($"Non-finite bind pose at {i}");
        }
    }

    internal void Compose(Span<Transform3D> poses)
    {
        for (int i = 0; i < Parents.Length; ++i)
            if (Parents[i] >= 0) poses[i] = poses[Parents[i]] * poses[i];
    }
}
