using Godot;

// TES3 geometry can move its painted surface independently of its transform.
// Sample the asset's four NiUVData curves against the scene clock.
internal sealed class IslandSurface
{
    internal readonly record struct Control(ushort Flags, float Rate, float Offset, float Start, float End)
    {
        internal static Control Read(BinaryReader r)
        {
            if (r.ReadInt32() != -1) throw new NotSupportedException("Chained UV controller");
            var clip = new Control(r.ReadUInt16(), r.ReadSingle(), r.ReadSingle(), r.ReadSingle(), r.ReadSingle());
            r.ReadInt32();
            if (r.ReadUInt16() != 0 || clip.End <= clip.Start) throw new NotSupportedException("UV controller set or time");
            return clip;
        }
        internal float At(double time)
        {
            double moment = time * Rate + Offset;
            float duration = End - Start;
            double lap = (moment - Start) / duration;
            return (Flags & 6) switch
            {
                0 => Start + (float)(lap - Math.Floor(lap)) * duration,
                2 => Start + (float)(1 - Math.Abs(1 - (lap - Math.Floor(lap / 2) * 2))) * duration,
                4 => Math.Clamp((float)moment, Start, End),
                _ => throw new InvalidDataException("Unknown controller cycle")
            };
        }
    }

    internal readonly record struct Key(float Time, float Value, float In, float Out);
    internal static Key[][] Read(BinaryReader reader)
    {
        var channels = new Key[4][];
        for (int i = 0; i < 4; i++)
        {
            uint count = reader.ReadUInt32();
            if (count > 65535) throw new InvalidDataException("UV keys");
            var keys = channels[i] = new Key[count];
            if (count == 0) continue;
            int mode = reader.ReadInt32();
            if (mode != 2) throw new NotSupportedException($"UV key mode {mode}");
            for (int n = 0; n < count; n++)
            {
                keys[n] = new(reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle(), reader.ReadSingle());
                if (n > 0 && keys[n].Time <= keys[n - 1].Time) throw new InvalidDataException("Out of order UV key");
            }
        }
        return channels;
    }

    private readonly StandardMaterial3D material;
    private readonly Control clock;
    private readonly Key[][] curves;
    internal IslandSurface(StandardMaterial3D target, Control time, Key[][] data)
    {
        material = target;
        clock = time;
        curves = data;
        Animate(0);
    }
    internal static float Sample(Key[] channel, float time, float fallback)
    {
        if (channel.Length == 0) return fallback;
        if (time <= channel[0].Time) return channel[0].Value;
        for (int n = 1; n < channel.Length; n++)
        {
            var a = channel[n - 1]; var b = channel[n];
            if (time > b.Time) continue;
            float t = (time - a.Time) / (b.Time - a.Time), v = 1 - t;
            return a.Value * (1 + 2 * t) * v * v + a.Out * t * v * v + b.Value * (3 - 2 * t) * t * t - b.In * t * t * v;
        }
        return channel[^1].Value;
    }

    internal void Animate(double seconds)
    {
        float t = clock.At(seconds);
        var scale = new Vector3(Sample(curves[2], t, 1), Sample(curves[3], t, 1), 1);
        var translation = new Vector3(-Sample(curves[0], t, 0), Sample(curves[1], t, 0), 0);
        material.Uv1Scale = scale;
        material.Uv1Offset = (Vector3.One - scale) * .5f + translation;
    }
}
