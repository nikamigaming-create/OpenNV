using Godot;
using OpenNV.Runtime.Formats.Gamebryo;
using OpenNV.Runtime.Content;
using OpenNV.Runtime.Campaigns.Classic.Native;

internal static class ClassicSignProbe
{
    internal static void CheckMaterials(string[] paths)
    {
        int first = 0, second = 0, sampled = 0;
        foreach (var path in paths)
        {
            var source = FalloutNifFile.Read(File.ReadAllBytes(path));
            foreach (var block in source.Blocks.Where(b => b.TypeName == "NiMaterialProperty"))
            {
                var mat = (FalloutNifMaterialProperty)source.ReadObject(block.Index);
                if (mat.Controller < 0) continue;
                var lamp = (FalloutNifMaterialColorController)source.ReadObject(mat.Controller);
                var rate = lamp.Time;
                FalloutNifControllerClock.Validate(rate);
                if (lamp.TargetColor != 3 || rate.Target != block.Index || (rate.Flags & 0x7e) != 8 ||
                    rate.StartTime != 0 || rate.Frequency != 1 || rate.Phase != 0)
                    throw new InvalidDataException("An alternating emitter lost its clock, material or target.");
                var sampler = new FalloutNifPoint3Animation(source, lamp.Interpolator);
                var on = sampler.Sample(0);
                var off = sampler.Sample(rate.StopTime / 2);
                if (on.X != mat.Emissive.R || on.Y != mat.Emissive.G || on.Z != mat.Emissive.B ||
                    (on == default) == (off == default))
                    throw new InvalidDataException("Material and source frame disagree.");
                for (int i = 0; i <= 1024; i++)
                {
                    var elapsed = i / 256d * rate.StopTime;
                    var value = sampler.Sample((float)FalloutNifControllerClock.Resolve(rate, elapsed));
                    if (value != (i % 256 < 128 ? on : off))
                        throw new InvalidDataException($"Lamp faded or switched at a different time ({elapsed}).");
                    sampled++;
                }
                if (on != default) first++;
                else second++;
                Console.WriteLine($"lamp={block.Index} first={on != default} period={rate.StopTime} seconds");
            }
        }
        if (first == 0 || second == 0) throw new InvalidDataException("At least one light per phase is required.");
        Console.WriteLine($"OPENNV_CLASSIC_LAMP_READBACK_PASS first={first} second={second} samples={sampled}");
    }

    internal static void Run()
    {
        // A two-pixel bulb, one constant pixel, one transparent pixel changing
        // to a bright colour, then a lamp flashing opposite the first.
        var colours = new byte[768];
        Array.Fill(colours, (byte)62, 3, 3);
        Array.Fill(colours, (byte)9, 6, 3);
        var a = new Fallout1NativeFrmFrame(3, 8, 2, 0, 0, 0, 7, 1, 0, 0, [1, 1, 1, 0, 2, 2, 2]);
        var b = a with { PaletteIndexes = [2, 2, 1, 1, 2, 2, 1] };
        var blink = new ClassicSignFrames(a, b, colours);
        if (blink.FramesPerSecond != 8 || blink.Pulses.Count != 2 || blink.Pulses[0].At.X != .5f || blink.Pulses[1].At.X != 6 ||
            !blink.Match([new(9, 0), new(2, 0)]).SequenceEqual([-1, 1]))
            throw new InvalidDataException("Stable or transparent sign pixels turned into animated lamps.");

        Vector3[] bulbs =
        [
            new(0, 0, 0), new(.1f, 0, 0), new(.1f, .1f, 0),
            new(0, 0, 0), new(.1f, .1f, 0), new(0, .1f, 0),
            new(3, 0, 0), new(3.1f, 0, 0), new(3, .1f, 0),
            new(0, -1, 0), new(3, -1, 0), new(3, -.5f, 0),
        ];
        var phases = blink.TrianglePhases(bulbs, [.. Enumerable.Range(0, bulbs.Length)], Transform3D.Identity, 35);
        if (!phases.SequenceEqual([1, 1, -1, 0]))
            throw new InvalidDataException("A split lamp changed phase at a seam, or a long support started blinking.");
        Reject(() => new ClassicSignFrames(a, a, colours));
        Reject(() => new ClassicSignFrames(a, b with { StoredFps = 0 }, colours));
        Reject(() => new ClassicSignFrames(a, b with { FrameX = 1 }, colours));
        Reject(() => blink.Match([Vector2.Zero, Vector2.Zero]));
        Console.WriteLine("OPENNV_CLASSIC_SIGN_PASS paired=true transparent=false seam=true rail=false static=false shifted=false");

        static void Reject(Action test)
        {
            try { test(); }
            catch (NotSupportedException) { return; }
            throw new InvalidDataException("Invalid alternating sign accepted.");
        }
    }
}
