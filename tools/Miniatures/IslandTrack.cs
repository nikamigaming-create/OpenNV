using Godot;

internal sealed class IslandTrack
{
    private readonly record struct Sample(float Time, Vector4 Value);
    private readonly Sample[] rotation, position, scale;
    private Sample[][]? axes;

    internal IslandTrack(BinaryReader reader)
    {
        Sample[] Read(int width)
        {
            int n = reader.ReadInt32();
            if (n == 0) return [];
            if ((uint)n > 1000000) throw new InvalidDataException("Key count");
            int mode = reader.ReadInt32();
            if (mode == 4 && width == 4)
            {
                reader.ReadSingle();
                axes = [Read(1), Read(1), Read(1)];
                return [];
            }
            int extra = mode switch
            {
                1 => 0,
                2 => width == 4 ? 0 : 2 * width,
                3 => 3,
                _ => throw new InvalidDataException($"Keyframe mode {mode}")
            };
            var samples = new Sample[n];
            for (int i = 0; i < n; i++)
            {
                float t = reader.ReadSingle();
                Vector4 v = default;
                for (int j = 0; j < width; j++) v[j] = reader.ReadSingle();
                samples[i] = new(t, v);
                reader.BaseStream.Position += extra * 4;
            }
            return samples;
        }
        rotation = Read(4);
        position = Read(3);
        scale = Read(1);
    }

    private static Vector4 At(Sample[] samples, float t, bool spherical = false)
    {
        if (samples.Length == 0) return default;
        if (t <= samples[0].Time) return samples[0].Value;
        int lo = 0, hi = samples.Length - 1;
        if (t >= samples[hi].Time) return samples[hi].Value;
        while (hi - lo > 1)
        {
            int k = (lo + hi) / 2;
            if (samples[k].Time <= t) lo = k;
            else hi = k;
        }
        var a = samples[lo];
        var b = samples[hi];
        float f = (t - a.Time) / (b.Time - a.Time);
        if (!spherical) return a.Value.Lerp(b.Value, f);
        static Quaternion Q(Vector4 v) => new Quaternion(v.Y, v.Z, v.W, v.X).Normalized();
        var q = Q(a.Value).Slerp(Q(b.Value), f);
        return new(q.W, q.X, q.Y, q.Z);
    }

    internal Transform3D Pose(float t, Transform3D bind)
    {
        var basis = bind.Basis;
        var p = bind.Origin;
        if (axes != null)
            basis = Basis.FromEuler(new(At(axes[0], t).X, At(axes[1], t).X, At(axes[2], t).X), EulerOrder.Xyz);
        else if (rotation.Length != 0)
        {
            var q = At(rotation, t, true);
            basis = new(new Quaternion(q.Y, q.Z, q.W, q.X).Normalized());
        }
        if (position.Length != 0)
        {
            var v = At(position, t);
            p = new(v.X, v.Y, v.Z);
        }
        if (scale.Length != 0) basis = basis.Orthonormalized().Scaled(Vector3.One * At(scale, t).X);
        return new(basis, p);
    }
}
