using System.Buffers.Binary;
using Godot;

// Skeletal transform channels only. Scalar tracks, behaviour graphs, annotations and gameplay
// events are not evaluated. Nothing here drives a reference across the world.
internal sealed class HavokClip
{
    private readonly record struct Curve(Vector4[] Points, byte[] Knots, int Degree)
    {
        internal Vector4 At(float frame)
        {
            if (Points.Length == 1) return Points[0];
            if (frame <= Knots[Degree]) return Points[0];
            if (frame >= Knots[Points.Length]) return Points[^1];
            int lo = Degree, hi = Points.Length;
            while (hi - lo > 1)
            {
                int mid = (hi + lo) / 2;
                if (frame < Knots[mid]) hi = mid;
                else lo = mid;
            }
            Span<Vector4> temp = stackalloc Vector4[4];
            for (int i = 0; i <= Degree; ++i) temp[i] = Points[lo - Degree + i];
            for (int row = 1; row <= Degree; ++row)
                for (int i = Degree; i >= row; --i)
                {
                    int first = lo - Degree + i, last = lo + i - row + 1;
                    float interval = Knots[last] - Knots[first];
                    float fraction = interval == 0 ? 0 : (frame - Knots[first]) / interval;
                    temp[i] = temp[i - 1].Lerp(temp[i], fraction);
                }
            return temp[Degree];
        }
    }

    private readonly record struct Track(Curve Translation, Curve Rotation, Curve Scale)
    {
        internal Transform3D Sample(float frame)
        {
            var q = Rotation.At(frame);
            var s = Scale.At(frame);
            var t = Translation.At(frame);
            var rotation = new Quaternion(q.X, q.Y, q.Z, q.W);
            if (rotation.LengthSquared() < 1e-6f) throw new InvalidDataException("Degenerate HKX rotation");
            return new(new Basis(rotation.Normalized()) * Basis.FromScale(new(s.X, s.Y, s.Z)), new(t.X, t.Y, t.Z));
        }
    }

    private ref struct Reader(ReadOnlySpan<byte> block)
    {
        private readonly ReadOnlySpan<byte> bytes = block;
        internal int Offset;
        private ReadOnlySpan<byte> Take(int size)
        {
            if (size < 0 || Offset > bytes.Length - size) throw new InvalidDataException("Short animation block");
            int p = Offset;
            Offset += size;
            return bytes.Slice(p, size);
        }

        private void Align() => Take((-Offset) & 3);
        private float Number()
        {
            float value = BinaryPrimitives.ReadSingleLittleEndian(Take(4));
            return float.IsFinite(value) ? value : throw new InvalidDataException("Invalid animation value");
        }

        private Curve Begin(byte mask)
        {
            if ((mask & 0xf0) == 0) return new(new Vector4[1], [], 0);
            int count = BinaryPrimitives.ReadUInt16LittleEndian(Take(2)) + 1;
            int degree = Take(1)[0];
            if (count <= degree || count > 260 || degree > 3) throw new InvalidDataException("Invalid animation spline");
            byte[] knots = Take(count + degree + 1).ToArray();
            for (int i = 1; i < knots.Length; ++i)
                if (knots[i] < knots[i - 1]) throw new InvalidDataException("Unordered animation knots");
            return new(new Vector4[count], knots, degree);
        }

        private Curve Axes(byte mask, float initial, int precision)
        {
            if ((mask & 0x88) != 0 || ((mask >> 4) & mask) != 0 || precision > 1)
                throw new InvalidDataException("Unknown position or scale format");
            var result = Begin(mask);
            Align();
            Vector4 low = new(initial, initial, initial, 0), span = default;
            for (int i = 0; i < 3; ++i)
            {
                if ((mask & (16 << i)) != 0)
                {
                    low[i] = Number();
                    span[i] = Number() - low[i];
                }
                else if ((mask & (1 << i)) != 0) low[i] = Number();
            }
            for (int j = 0; j < result.Points.Length; ++j)
            {
                var point = low;
                for (int i = 0; i < 3; ++i)
                    if ((mask & (16 << i)) != 0)
                        point[i] += span[i] * (precision == 0 ? Take(1)[0] / 255f :
                            BinaryPrimitives.ReadUInt16LittleEndian(Take(2)) / 65535f);
                result.Points[j] = point;
            }
            Align();
            return result;
        }

        private Curve Turns(byte mask, int format)
        {
            if (mask == 0) return new([new(0, 0, 0, 1)], [], 0);
            if (format != 1) throw new NotSupportedException($"HKX rotation encoding {format}");
            var result = Begin(mask);
            for (int i = 0; i < result.Points.Length; ++i)
            {
                var packed = Take(5);
                ulong word = BinaryPrimitives.ReadUInt32LittleEndian(packed) | (ulong)packed[4] << 32;
                int omitted = (int)(word >> 36) & 3;
                Vector4 value = default;
                for (int lane = 0, bit = 0; lane < 4; ++lane)
                {
                    if (lane == omitted) continue;
                    value[lane] = ((int)(word >> bit & 4095) - 2047) * (.7071067811865476f / 2047);
                    bit += 12;
                }
                float rest = 1 - value.LengthSquared();
                if (rest < -.001f) throw new InvalidDataException("Invalid HKX quaternion");
                value[omitted] = MathF.Sqrt(Math.Max(0, rest)) * ((word & (1ul << 38)) == 0 ? 1 : -1);
                result.Points[i] = value;
            }
            Align();
            return result;
        }

        internal Track Read(int index)
        {
            int i = index * 4;
            int format = bytes[i];
            return new(Axes(bytes[i + 1], 0, format & 3), Turns(bytes[i + 2], (format >> 2) & 15),
                Axes(bytes[i + 3], 1, format >> 6));
        }
    }

    private readonly Track[][] blocks;
    private readonly int[] mapping;
    private readonly int span;
    private readonly HavokSkeleton rig;
    internal readonly int Frames, ScalarTracks;
    internal readonly float Duration;
    internal readonly Vector3? Displacement;
    internal int BlockCount => blocks.Length;

    internal HavokClip(HavokPack pack, HavokSkeleton skeleton)
    {
        rig = skeleton;
        int source = pack.Single("hkaSplineCompressedAnimation");
        int binding = pack.Single("hkaAnimationBinding");
        if (pack.Version != rig.Version || pack.Target(binding + 24) != source ||
            !pack.Name(binding + 16).Equals(rig.Root, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Unbound animation");
        int count = pack.Int(source + 24);
        ScalarTracks = pack.Int(source + 28);
        Frames = pack.Int(source + 56);
        int total = pack.Int(source + 60);
        span = pack.Int(source + 64) - 1;
        int masks = pack.Int(source + 68);
        Duration = pack.Float(source + 20);
        if (count <= 0 || count > rig.Names.Length || ScalarTracks is < 0 or > 4096 ||
            Frames is < 2 or > 1000000 || span is < 1 or > 255 ||
            total != (Frames - 2) / span + 1 || masks < 4 * count + ScalarTracks ||
            !float.IsFinite(Duration) || Duration <= 0)
            throw new InvalidDataException("Invalid animation channel ranges");
        int mapped = pack.Int(binding + 40);
        if (mapped != count && (mapped != 0 || count != rig.Names.Length))
            throw new InvalidDataException("Incomplete animation binding");
        int table = pack.Array(binding + 32, mapped, 2);
        mapping = new int[count];
        var found = new HashSet<int>();
        for (int i = 0; i < count; i++)
        {
            int bone = mapped == 0 ? i : BinaryPrimitives.ReadInt16LittleEndian(pack.Read(table + i * 2, 2));
            if ((uint)bone >= rig.Names.Length || !found.Add(bone)) throw new InvalidDataException("Bad animation bone");
            mapping[i] = bone;
        }
        int starts = pack.Array(source + 88, total, 4);
        int ends = pack.Array(source + 104, total, 4);
        int length = pack.Int(source + 160);
        int data = pack.Array(source + 152, length, 1);
        blocks = new Track[total][];
        for (int k = 0; k < total; ++k)
        {
            int start = pack.Int(starts + k * 4);
            int next = k + 1 == total ? length : pack.Int(starts + k * 4 + 4);
            int size = pack.Int(ends + k * 4);
            if (start < 0 || next > length || size < masks || next - start < size)
                throw new InvalidDataException("Animation block exceeds stream");
            var input = new Reader(pack.Read(data + start, size)) { Offset = masks };
            var part = blocks[k] = new Track[count];
            for (int i = 0; i < part.Length; ++i) part[i] = input.Read(i);
            if (input.Offset != size) throw new InvalidDataException("Unexpected bytes before scalar tracks");
        }

        int motion = pack.Target(source + 32);
        if (motion >= 0)
        {
            if (pack.Version != 11 || !pack.Of("hkaDefaultAnimatedReferenceFrame").Contains(motion))
                throw new NotSupportedException("Unsupported extracted motion");
            int samples = pack.Int(motion + 80);
            int first = pack.Array(motion + 72, samples, 16);
            if (samples < 2 || Math.Abs(pack.Float(motion + 64) - Duration) > .001f)
                throw new InvalidDataException("Root motion timeline");
            Displacement = pack.Point(first + (samples - 1) * 16) - pack.Point(first);
        }
    }

    internal void Sample(float time, Span<Transform3D> pose)
    {
        float f = Math.Clamp(time / Duration, 0, 1) * (Frames - 1);
        int block = Math.Min(blocks.Length - 1, (int)f / span);
        rig.Rest.CopyTo(pose);
        for (int i = 0; i < mapping.Length; ++i)
            pose[mapping[i]] = blocks[block][i].Sample(f - block * span);
        rig.Compose(pose);
    }

    internal static void Fixture()
    {
        var curve = new Curve([Vector4.Zero, Vector4.One, Vector4.Zero], [0, 0, 0, 8, 8, 8], 2);
        if (Math.Abs(curve.At(4).X - .5f) > 1e-6 || curve.At(8) != Vector4.Zero)
            throw new InvalidDataException("Quadratic spline test failed");
        var input = new Reader([0x45, 0, 15, 0, 255, 247, 127, 255, 55, 0, 0, 0]) { Offset = 4 };
        if (!input.Read(0).Sample(0).IsEqualApprox(Transform3D.Identity)) throw new InvalidDataException("Packed identity rotation");
    }
}
